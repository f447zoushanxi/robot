import unittest

from robot_task_brain import ALLOWED_ACTIONS, plan_from_text, validate_model_plan


class TaskBrainTest(unittest.TestCase):
    def test_stop_is_single_action(self):
        plan = plan_from_text("请停下")
        self.assertEqual(plan["intent"], "stop")
        self.assertEqual([x["action"] for x in plan["steps"]], ["stop"])

    def test_towel_plan_is_bounded(self):
        plan = plan_from_text("请帮我叠毛巾")
        actions = [x["action"] for x in plan["steps"]]
        self.assertEqual(plan["intent"], "fold_towel")
        self.assertTrue(plan["requires_confirmation"])
        self.assertEqual(len(actions), 8)
        self.assertEqual(actions[-1], "verify_cloth_fold")
        self.assertTrue(set(actions) <= ALLOWED_ACTIONS)

    def test_unknown_request_is_clarification(self):
        plan = plan_from_text("做点什么")
        self.assertEqual(plan["intent"], "clarify")
        self.assertEqual(plan["steps"][0]["action"], "ask_user")

    def test_reject_unknown_hardware_action(self):
        candidate = {"version": 1, "intent": "navigate",
                     "steps": [{"action": "set_motor_pwm", "parameters": {"value": 255}}]}
        with self.assertRaises(ValueError):
            validate_model_plan(candidate)

    def test_reject_untrusted_location(self):
        candidate = {"version": 1, "intent": "navigate",
                     "steps": [{"action": "navigate_to_named_location", "parameters": {"location": "../../etc"}}]}
        with self.assertRaises(ValueError):
            validate_model_plan(candidate)


if __name__ == "__main__":
    unittest.main()
