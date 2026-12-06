from dataclasses import asdict
from itertools import combinations
import json
from pathlib import Path
import random
import tempfile
import unittest

from recsys.models import INDIAN_STATES, load_catalog, Interaction, Item, Merchant
from recsys.search import RecommendationGraph, Constraints, solve_slate, hard_reasons, select_pool
from recsys.planning import Facts, ACTION_MAP, plan_campaign, goal, CampaignController
from recsys.uncertainty import BetaBelief, BeliefModel
from recsys.rl import QPolicy, encode_state
from recsys.platform import Platform
from recsys.simulation import Simulator, train_policy
from recsys.evaluation import evaluate
from recsys.genai import FairnessAgent, LLMClient, LLMConfig, PlatformCoordinatorAgent, RecommenderAgent


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_catalog()
        self.user = self.catalog.users["u0"]

    def test_bfs_paths_are_edges_and_reach_all_items(self):
        graph = RecommendationGraph(self.catalog)
        paths = graph.retrieve("u0")
        self.assertEqual(set(paths), set(self.catalog.items))
        self.assertEqual(len(paths["i000"]), 3)
        for path in paths.values():
            self.assertLessEqual(len(path), 5)
            for a,b in zip(path, path[1:]):
                self.assertIn(b, graph.edges[a])

    def test_reviews_and_history_are_in_graph(self):
        self.catalog.interactions.append(Interaction("u0", "i110", "review", 1, .8, True))
        graph = RecommendationGraph(self.catalog)
        self.assertIn("item:i110", graph.edges["user:u0"])
        self.assertIn("item:i110", graph.edges["review:0"])

    def test_negative_interactions_do_not_create_positive_graph_shortcuts(self):
        self.catalog.interactions.extend([
            Interaction("u0", "i110", "reject", 1),
            Interaction("u0", "i220", "review", 2, .15, True),
            Interaction("u0", "i330", "ignore", 3),
        ])
        graph = RecommendationGraph(self.catalog)
        self.assertNotIn("item:i110", graph.edges["user:u0"])
        self.assertNotIn("item:i220", graph.edges["user:u0"])
        self.assertNotIn("item:i330", graph.edges["user:u0"])

    def test_independent_hard_filters_and_no_silent_relaxation(self):
        item = self.catalog.items["i410"]
        self.user.region, self.user.budget = "Telangana", 1
        self.user.allowed_categories = ["books"]
        self.user.recent = [item.id, item.id]
        item.stock = 0
        reasons = hard_reasons(item, self.user, Constraints())
        self.assertEqual(len(reasons), 5)
        result = solve_slate([item], self.user, {item.id:1}, Constraints(), self.catalog)
        self.assertEqual(result.status, "infeasible")
        self.assertEqual(result.items, [])

    def test_exact_csp_matches_independent_bruteforce(self):
        rng = random.Random(9)
        self.user.budget = 100
        items = list(self.catalog.items.values())[:12]
        for _ in range(10):
            scores = {i.id:rng.random() for i in items}
            c = Constraints(total_budget=70, diversity_weight=.4, fairness_weight=.3)
            result = solve_slate(items, self.user, scores, c, self.catalog, pool_limit=None)
            def objective(slate):
                return sum(scores[i.id] for i in slate)-.4*max(0,2-len({i.category for i in slate}))-.3*max(0,2-len({i.merchant for i in slate}))
            brute = max(objective(s) for s in combinations(items,3) if sum(i.price for i in s)<=70)
            self.assertAlmostEqual(result.score, brute)

    def test_cart_budget_and_short_slate(self):
        items = list(self.catalog.items.values())
        c = Constraints(total_budget=8)
        result = solve_slate(items, self.user, {i.id:1 for i in items}, c, self.catalog, pool_limit=None)
        self.assertEqual(len(result.items), 1)
        self.assertLessEqual(sum(i.price for i in result.items), 8)
        self.assertEqual(result.status, "tradeoff")

    def test_mandatory_categories_never_relaxed_for_diversity(self):
        self.user.allowed_categories = ["books"]
        items = list(self.catalog.items.values())
        result = solve_slate(items,self.user,{i.id:1 for i in items},Constraints(),self.catalog)
        self.assertTrue(all(i.category == "books" for i in result.items))
        self.assertTrue(any("diversity" in e for e in result.explanations))


class PlanningTests(unittest.TestCase):
    def test_plan_has_valid_preconditions_and_reaches_goal(self):
        for initial in (Facts(), Facts(affordable=False,rested=False), Facts(known=True, supported=True)):
            result = plan_campaign(initial)
            current = initial
            for name in result["actions"]:
                self.assertTrue(ACTION_MAP[name].applicable(current))
                current = ACTION_MAP[name].apply(current)
            self.assertTrue(goal(current))
        self.assertAlmostEqual(plan_campaign(Facts())["cost"], 3.9)

    def test_failed_effect_is_not_assumed_and_rejection_replans(self):
        user = load_catalog().users["u0"]
        controller = CampaignController()
        self.assertEqual(controller.next_action(user), "ask_preference")
        controller.observe(user.id,"ask_preference",True)
        self.assertEqual(controller.next_action(user), "familiar")
        controller.observe(user.id,"familiar",False)
        self.assertFalse(controller.facts[user.id].supported)
        user.last_feedback = "reject"
        controller.next_action(user)
        self.assertIn("reject",controller.replans[-1]["reasons"])

    def test_budget_and_interest_changes_invalidate_plan(self):
        user = load_catalog().users["u0"]
        controller = CampaignController()
        controller.next_action(user)
        controller.observe(user.id,"ask_preference",True)
        user.budget = 10
        self.assertEqual(controller.next_action(user), "lower_cost_alternative")
        self.assertIn("budget_change",controller.replans[-1]["reasons"])
        user.declared_category = "sports"
        self.assertEqual(controller.next_action(user), "ask_preference")
        self.assertIn("new_interest",controller.replans[-1]["reasons"])

    def test_confident_preference_skips_redundant_clarification_stall(self):
        user = load_catalog().users["u0"]
        controller = CampaignController()
        action = controller.next_action(user, preference_confident=True)
        self.assertEqual(action, "familiar")
        self.assertTrue(controller.facts[user.id].known)


class UncertaintyTests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_catalog()
        self.model = BeliefModel(self.catalog)
        self.item = self.catalog.items["i000"]

    def test_beta_update_and_decay_towards_prior(self):
        belief = BetaBelief()
        belief.update(1,2)
        self.assertAlmostEqual(belief.mean,2/3)
        belief.decay(.5)
        self.assertEqual((belief.alpha,belief.beta),(3,2))

    def test_click_is_weak_gift_is_discounted(self):
        prior = self.model.preferences["u0","books"].mean
        self.model.observe(Interaction("u0",self.item.id,"click",0),self.item)
        click_gain = self.model.preferences["u0","books"].mean-prior
        gift = BeliefModel(self.catalog)
        gift.observe(Interaction("u0",self.item.id,"purchase",0,gift=True),self.item)
        real = BeliefModel(self.catalog)
        real.observe(Interaction("u0",self.item.id,"purchase",0),self.item)
        self.assertGreater(click_gain,0)
        self.assertLess(gift.preferences["u0","books"].mean,real.preferences["u0","books"].mean)
        self.assertGreater(real.preferences["u0","books"].std,.15)

    def test_unattended_silence_not_preference_dislike(self):
        before = asdict(self.model.preferences["u0","books"])
        self.model.observe(Interaction("u0",self.item.id,"ignore",0,attentive=False),self.item)
        self.assertEqual(before,asdict(self.model.preferences["u0","books"]))

    def test_verified_review_has_more_evidence(self):
        weak = BeliefModel(self.catalog)
        strong = BeliefModel(self.catalog)
        weak.observe(Interaction("u0",self.item.id,"review",0,.1,False),self.item)
        strong.observe(Interaction("u0",self.item.id,"review",0,.1,True),self.item)
        self.assertLess(strong.preferences["u0","books"].mean,weak.preferences["u0","books"].mean)

    def test_merchant_claims_do_not_create_trust(self):
        before = self.model.claims["m0"].mean
        self.item.claimed_quality = 1
        self.model.predict(self.catalog.users["u0"],self.item)
        self.assertEqual(before,self.model.claims["m0"].mean)
        self.model.observe(Interaction("u0",self.item.id,"review",0,.1,True,fulfilled=False),self.item)
        self.assertLess(self.model.claims["m0"].mean,before)
        self.assertLess(self.model.reliability["m0"].mean,.6)

    def test_review_corroboration_does_not_double_count_transaction(self):
        purchase = Interaction("u0",self.item.id,"purchase",1,fulfilled=True)
        review = Interaction("u0",self.item.id,"review",1,.9,True,fulfilled=True)
        self.model.observe(purchase,self.item)
        reliability = asdict(self.model.reliability["m0"])
        self.model.observe(review,self.item)
        self.assertEqual(reliability,asdict(self.model.reliability["m0"]))
        self.assertGreater(self.model.claims["m0"].mean,.5)
        self.assertGreater(self.model.reviewers["u0"].mean,.5)

    def test_item_level_residuals_distinguish_same_category_items(self):
        user = self.catalog.users["u0"]
        liked_book = self.catalog.items["i000"]
        rejected_book = self.catalog.items["i001"]
        self.model.observe(Interaction("u0", liked_book.id, "purchase", 1, fulfilled=True), liked_book)
        self.model.observe(Interaction("u0", rejected_book.id, "reject", 2), rejected_book)
        p_liked = self.model.predict(user, liked_book)
        p_rejected = self.model.predict(user, rejected_book)
        self.assertGreater(p_liked["effective_preference"], p_rejected["effective_preference"])
        self.assertGreater(p_liked["purchase_probability"], p_rejected["purchase_probability"])


class RLTests(unittest.TestCase):
    def test_q_update_terminal_and_discounted_bootstrap(self):
        policy = QPolicy(alpha=.5,gamma=.9)
        policy.q["next"] = [2,1,0,0,0]
        policy.update("state",0,1,"next",elapsed=2)
        self.assertAlmostEqual(policy.q["state"][0],.5*(1+.81*2))
        policy.update("terminal_state",1,1,"next",terminal=True)
        self.assertAlmostEqual(policy.q["terminal_state"][1],.5)

    def test_saved_frozen_policy_roundtrip(self):
        policy = QPolicy()
        policy.update("x",2,3,"end",terminal=True)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"policy.json"
            policy.save(path)
            loaded = QPolicy.load(path)
            self.assertEqual(loaded.q,policy.q)
            self.assertEqual(loaded.choose("x"),2)

    def test_context_changes_with_budget_satisfaction_and_history(self):
        catalog = load_catalog()
        beliefs = BeliefModel(catalog)
        user = catalog.users["u0"]
        before = encode_state(user,catalog,beliefs)
        user.budget,user.satisfaction,user.recent_categories = 90,.2,["books"]*4
        self.assertNotEqual(before,encode_state(user,catalog,beliefs))

    def test_double_q_and_unseen_state_action_prior(self):
        policy = QPolicy(seed=3, alpha=0.5, gamma=0.9)
        for _ in range(10):
            policy.update_double("seen", 2, 1.5, "seen", terminal=True)
            policy.update_double("seen", 0, 0.1, "seen", terminal=True)
        self.assertEqual(policy.choose("seen"), 2)
        self.assertEqual(policy.choose("unseen_cold_state"), 2)


class IntegrationTests(unittest.TestCase):
    def test_deterministic_seed_and_dynamic_scenarios(self):
        a,b = Simulator(42),Simulator(42)
        first,second = a.run(24,keep_trace=True),b.run(24)
        self.assertEqual(first,second)
        self.assertEqual(first["hard_violations"],0)
        expected = {"price_change","negative_review","budget_change","new_merchant","interest_shift","stock_outage","popularity_growth","merchant_response"}
        self.assertTrue(expected <= {e["kind"] for e in a.events})
        traces = [t for t in a.trace if t["items"]]
        self.assertTrue(traces)
        self.assertTrue(all(t["decision"]["paths"] for t in traces))
        self.assertTrue(any("budget_change" in r["reasons"] for r in a.platform.planner.replans))

    def test_training_changes_policy_and_evaluation_is_frozen(self):
        policy = train_policy(episodes=2,rounds=8)
        self.assertTrue(policy.q)
        before = json.dumps(policy.q,sort_keys=True)
        Simulator(101,policy).run(8)
        self.assertEqual(before,json.dumps(policy.q,sort_keys=True))

    def test_evaluation_rejects_training_overlap(self):
        policy = QPolicy()
        policy.metadata = {"environment_seed_start":500000,"environment_seed_stop_exclusive":500002}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"policy.json"
            policy.save(path)
            with self.assertRaises(ValueError):
                evaluate(path,folder,seeds=[500000],rounds=1)

    def test_hidden_preferences_are_not_part_of_public_catalog(self):
        simulator = Simulator(42)
        payload = json.dumps(asdict(simulator.catalog))
        self.assertNotIn("hidden_preferences",payload)
        self.assertFalse(hasattr(simulator.platform,"hidden_preferences"))

    def test_purchase_baseline_selects_highest_feasible_probabilities(self):
        catalog = load_catalog()
        platform = Platform(catalog,approach="personalized",planning=False)
        user = catalog.users["u0"]
        result = platform.recommend(user)
        feasible = [i for i in catalog.items.values() if not hard_reasons(i,user,Constraints())]
        top = sorted((platform.beliefs.predict(user,i)["purchase_probability"] for i in feasible),reverse=True)[:3]
        actual = sorted((result["predictions"][i]["purchase_probability"] for i in result["items"]),reverse=True)
        self.assertEqual(actual,top)

    def test_introduction_effect_requires_positive_alternative_category(self):
        simulator = Simulator(42)
        simulator.run(24,keep_trace=True)
        introductions = [row for row in simulator.trace if row['intent']=='introduce_category']
        self.assertTrue(introductions)
        for row in introductions:
            decision = row['decision']
            expected = any(simulator.catalog.items[e['item']].category != decision['favorite_category']
                           for e in row['observations'] if e['kind'] in {'click','like','purchase'})
            self.assertEqual(expected,row['observed_effect_success'])

    def test_select_pool_preserves_low_exposure_merchants_within_limit(self):
        catalog = load_catalog()
        catalog.merchants["m5"] = Merchant("m5", "Newcomer")
        for m in catalog.merchants.values():
            if m.id != "m5":
                m.exposure = 50
        low_item = Item("new_m5", "Low exposure book", "books", "m5", 10.0, 20, list(INDIAN_STATES), 0, 0.85)
        catalog.items[low_item.id] = low_item
        items = list(catalog.items.values())
        scores = {i.id: (0.1 if i.id == low_item.id else 1.0 + 0.01 * idx) for idx, i in enumerate(items)}
        pool = select_pool(items, scores, catalog, limit=12)
        self.assertLessEqual(len(pool), 12)
        self.assertIn(low_item.id, {i.id for i in pool})

    def test_recommendations_return_distinct_product_names(self):
        catalog = load_catalog()
        self.assertEqual(len({i.name for i in catalog.items.values()}), len(catalog.items))
        platform = Platform(catalog)
        for user in catalog.users.values():
            rec = platform.recommend(user, allow_info_actions=False)
            names = [catalog.items[iid].name for iid in rec["items"]]
            self.assertEqual(len(names), len(set(names)))

    def test_corroborated_quality_influences_purchase_probability(self):
        catalog = load_catalog()
        model = BeliefModel(catalog)
        user = catalog.users["u0"]
        item = catalog.items["i000"]
        uncorroborated = model.predict(user, item)["purchase_probability"]
        # Corroborate high claim accuracy through verified fulfilled reviews.
        for r in range(3):
            model.observe(Interaction("u0", item.id, "review", r, item.claimed_quality, True, fulfilled=True), item)
        corroborated = model.predict(user, item)["purchase_probability"]
        self.assertGreater(corroborated, uncorroborated)


class GenAITests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_catalog()
        self.platform = Platform(self.catalog)
        self.coordinator = PlatformCoordinatorAgent(LLMClient(LLMConfig(mode="offline")))

    def test_nl_parser_extracts_constraints_and_strategy(self):
        user = self.catalog.users["u0"]
        parsed = self.coordinator.recommender.parse_user_message(
            "Only books and tech under 22 with total budget 40 for diverse variety",
            user,
            self.catalog,
        )
        self.assertEqual(parsed["budget"], 22.0)
        self.assertEqual(parsed["total_budget"], 40.0)
        self.assertEqual(parsed["allowed_categories"], ["books", "tech"])
        self.assertEqual(parsed["strategy_hint"], "diverse")
        parsed_state = self.coordinator.recommender.parse_user_message(
            "Recommend books under 30 in Tamil Nadu",
            user,
            self.catalog,
        )
        self.assertEqual(parsed_state["region"], "Tamil Nadu")

    def test_grounded_explanation_never_invents_items(self):
        user = self.catalog.users["u0"]
        out = self.coordinator.handle_chat_turn(
            self.platform, user, "Recommend tech or books under 30"
        )
        items = out["decision"]["items"]
        self.assertTrue(items)
        self.assertEqual(set(out["explanation"]["item_explanations"].keys()), set(items))

    def test_fairness_agent_detects_merchant_imbalance(self):
        self.catalog.merchants["m0"].exposure = 100
        audit = FairnessAgent(LLMClient(LLMConfig(mode="offline"))).audit(self.catalog)
        self.assertEqual(audit["status"], "imbalanced")
        self.assertLess(audit["merchant_jain"], 0.5)
        self.assertIn("m1", audit["underexposed_merchants"])

    def test_feedback_turn_updates_beliefs_and_satisfaction(self):
        user = self.catalog.users["u0"]
        before_sat = user.satisfaction
        res = self.coordinator.handle_feedback_turn(self.platform, user, "i000", "purchase", round_no=1)
        self.assertGreater(res["user_satisfaction"], before_sat)
        self.assertGreater(res["beliefs"]["books"]["mean"], 0.6)


class APITests(unittest.TestCase):
    def test_fastapi_endpoints(self):
        from fastapi.testclient import TestClient
        from recsys.api import app

        client = TestClient(app)
        self.assertEqual(client.get("/").status_code, 200)
        state_res = client.get("/api/state")
        self.assertEqual(state_res.status_code, 200)
        self.assertIn("users", state_res.json())
        self.assertEqual(len(state_res.json()["states"]), 29)
        self.assertIn("Telangana", state_res.json()["states"])

        team_res = client.get("/api/team")
        self.assertEqual(team_res.status_code, 200)
        members = team_res.json()["members"]
        self.assertEqual(len(members), 10)
        self.assertTrue(all(m.get("responsibility") and m.get("files") for m in members))

        patch_res = client.patch("/api/user/u0", json={"budget": 35, "region": "Telangana"})
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(patch_res.json()["users"]["u0"]["region"], "Telangana")
        self.assertEqual(client.patch("/api/user/u0", json={"region": "Atlantis"}).status_code, 400)

        chat_res = client.post("/api/chat", json={"user_id": "u0", "message": "Recommend diverse books under 30"})
        self.assertEqual(chat_res.status_code, 200)
        chat_data = chat_res.json()
        self.assertTrue(chat_data["decision"]["items"])

        first_item = chat_data["decision"]["items"][0]
        rec_res = client.get("/api/recommendations/u0")
        self.assertEqual(rec_res.status_code, 200)
        self.assertTrue(rec_res.json()["decision"]["items"])

        fb_res = client.post("/api/feedback", json={"user_id": "u0", "item_id": first_item, "kind": "like"})
        self.assertEqual(fb_res.status_code, 200)

        rev_res = client.post(
            "/api/feedback",
            json={"user_id": "u0", "item_id": first_item, "kind": "review", "rating": 0.9, "review_text": "Great build quality"},
        )
        self.assertEqual(rev_res.status_code, 200)

        item_res = client.get(f"/api/item/{first_item}?user_id=u0")
        self.assertEqual(item_res.status_code, 200)
        item_data = item_res.json()
        self.assertEqual(item_data["item"]["id"], first_item)
        self.assertTrue(any(r["comment"] == "Great build quality" for r in item_data["reviews"]))
        self.assertTrue(item_data["related_items"])

        self.assertEqual(client.post("/api/arena/init", json={"seed": 42}).status_code, 200)
        step_res = client.post("/api/arena/step")
        self.assertEqual(step_res.status_code, 200)
        self.assertEqual(step_res.json()["round"], 1)

        cfg_res = client.post("/api/llm/config", json={"mode": "offline"})
        self.assertEqual(cfg_res.status_code, 200)
        self.assertEqual(cfg_res.json()["llm_status"]["active_provider"], "structured_fallback")
        self.assertTrue(client.post("/api/llm/test").json()["ok"])
        self.assertEqual(client.post("/api/reset").status_code, 200)


class AuthTests(unittest.TestCase):
    def test_auth_service_and_endpoints(self):
        from fastapi.testclient import TestClient
        from recsys.auth import AuthService, hash_password, verify_password
        import recsys.api as api_mod

        digest = hash_password("mysecret99")
        self.assertTrue(digest.startswith("scrypt$"))
        self.assertNotIn("mysecret99", digest)
        self.assertTrue(verify_password("mysecret99", digest))
        self.assertFalse(verify_password("wrong", digest))

        orig_auth = api_mod.state.auth
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            api_mod.state.reset_interactive()
            api_mod.state.auth = AuthService(
                api_mod.state.catalog,
                store_path=tmp_dir / "auth_users.json",
                secret_path=tmp_dir / ".auth_secret",
            )
            try:
                client = TestClient(api_mod.app)
                me_guest = client.get("/api/auth/me")
                self.assertEqual(me_guest.status_code, 200)
                self.assertFalse(me_guest.json()["authenticated"])

                reg_res = client.post(
                    "/api/auth/register",
                    json={
                        "username": "Maya.Shop",
                        "password": "password123",
                        "name": "Maya",
                        "budget": 55,
                        "region": "Karnataka",
                        "declared_category": "tech",
                    },
                )
                self.assertEqual(reg_res.status_code, 200)
                reg_data = reg_res.json()
                self.assertTrue(reg_data["authenticated"])
                maya_uid = reg_data["user"]["user_id"]
                self.assertEqual(reg_data["user"]["username"], "maya.shop")
                self.assertEqual(reg_data["state"]["users"][maya_uid]["region"], "Karnataka")

                dup_res = client.post(
                    "/api/auth/register",
                    json={
                        "username": "maya.shop",
                        "password": "password123",
                        "name": "Maya",
                    },
                )
                self.assertEqual(dup_res.status_code, 409)

                me_auth = client.get("/api/auth/me")
                self.assertEqual(me_auth.status_code, 200)
                self.assertTrue(me_auth.json()["authenticated"])
                self.assertEqual(me_auth.json()["user"]["user_id"], maya_uid)

                # Logged-in shopper cannot impersonate another shopper (u0).
                self.assertEqual(
                    client.patch("/api/user/u0", json={"budget": 999}).status_code,
                    403,
                )
                self.assertEqual(
                    client.post("/api/chat", json={"user_id": "u0", "message": "books"}).status_code,
                    403,
                )
                self.assertEqual(
                    client.post("/api/feedback", json={"user_id": "u0", "item_id": "i000", "kind": "like"}).status_code,
                    403,
                )

                # Authenticated actions for own profile ("me" or own user_id) succeed.
                self.assertEqual(
                    client.patch("/api/user/me", json={"budget": 60}).status_code,
                    200,
                )
                # Password change requires the current password and a valid new one.
                self.assertEqual(
                    client.post("/api/auth/password", json={"current_password": "nope", "new_password": "newpass456"}).status_code,
                    400,
                )
                self.assertEqual(
                    client.post("/api/auth/password", json={"current_password": "password123", "new_password": "newpass456"}).status_code,
                    200,
                )

                rec_me = client.get("/api/recommendations/me")
                self.assertEqual(rec_me.status_code, 200)
                self.assertTrue(rec_me.json()["decision"]["items"])

                # Session and custom user remain valid after reset.
                reset_res = client.post("/api/reset")
                self.assertEqual(reset_res.status_code, 200)
                self.assertTrue(reset_res.json()["auth"]["authenticated"])
                self.assertIn(maya_uid, reset_res.json()["users"])

                # Logout revokes session and clears auth cookie.
                token_before = client.cookies.get("rec_session")
                self.assertTrue(token_before)
                self.assertEqual(client.post("/api/auth/logout").status_code, 200)
                self.assertFalse(client.get("/api/auth/me").json()["authenticated"])
                client.cookies.set("rec_session", token_before)
                self.assertEqual(client.get("/api/auth/me").status_code, 401)
                client.cookies.clear()

                # Login rejects wrong password and accepts seeded demo credentials.
                bad_login = client.post("/api/auth/login", json={"username": "aarav", "password": "wrong"})
                self.assertEqual(bad_login.status_code, 401)
                ok_login = client.post("/api/auth/login", json={"username": "aarav", "password": "demo123"})
                self.assertEqual(ok_login.status_code, 200)
                self.assertEqual(ok_login.json()["user"]["user_id"], "u0")

                old_pw = client.post("/api/auth/login", json={"username": "maya.shop", "password": "password123"})
                self.assertEqual(old_pw.status_code, 401)
                new_pw = client.post("/api/auth/login", json={"username": "maya.shop", "password": "newpass456"})
                self.assertEqual(new_pw.status_code, 200)
            finally:
                api_mod.state.auth = orig_auth
                api_mod.state.reset_interactive()


if __name__ == "__main__":
    unittest.main()
