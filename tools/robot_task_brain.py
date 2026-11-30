#!/usr/bin/env python3
"""Constrained task planner for the home robot. Planning only, no hardware control."""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, List

PLAN_VERSION = 1
ALLOWED_INTENTS = {"stop", "navigate", "deliver_water", "fold_towel", "clarify"}
ALLOWED_ACTIONS = {
    "stop", "navigate_to_named_location", "detect_object", "approach_object",
    "pick_object", "find_person", "hand_over_object", "inspect_cloth_surface",
    "locate_cloth_corners", "grasp_cloth_edge", "lift_and_align_cloth",
    "fold_cloth_once", "place_cloth", "verify_cloth_fold", "ask_user",
}
KNOWN_OBJECTS = {"bottle", "cup", "person", "towel", "cloth", "chair", "table", "door"}
KNOWN_LOCATIONS = {"kitchen", "living_room", "bedroom", "user_location", "user_provided_location"}


def step(action: str, **parameters: Any) -> Dict[str, Any]:
    if action not in ALLOWED_ACTIONS:
        raise ValueError(f"未知动作：{action}")
    return {"action": action, "parameters": parameters}


def make_plan(intent: str, steps: List[Dict[str, Any]], confirmation: bool, note: str) -> Dict[str, Any]:
    return {"version": PLAN_VERSION, "intent": intent, "steps": steps,
            "requires_confirmation": confirmation, "note": note[:240]}


def plan_from_text(text: str) -> Dict[str, Any]:
    """生成确定性的受限计划；不发布 ROS 指令，不控制硬件。"""
    normalized = " ".join(text.strip().lower().split())
    if not normalized:
        return make_plan("clarify", [step("ask_user")], True, "请重复任务。")
    if any(word in normalized for word in ("停止", "停下", "stop")):
        return make_plan("stop", [step("stop")], False, "")
    if "叠" in normalized and any(word in normalized for word in ("衣服", "衣物", "毛巾", "布")):
        return make_plan("fold_towel", [
            step("inspect_cloth_surface", object="towel"),
            step("locate_cloth_corners", object="towel"),
            step("grasp_cloth_edge", object="towel"),
            step("lift_and_align_cloth", object="towel"),
            step("fold_cloth_once", object="towel", fold="half"),
            step("fold_cloth_once", object="towel", fold="half_again"),
            step("place_cloth", object="towel"),
            step("verify_cloth_fold", object="towel"),
        ], True, "仅生成受限折叠计划；执行前须进行工作区安全确认。")
    if any(word in normalized for word in ("递水", "送水")):
        return make_plan("deliver_water", [
            step("detect_object", object="bottle"), step("approach_object", object="bottle"),
            step("pick_object", object="bottle"),
            step("navigate_to_named_location", location="user_location"),
            step("find_person"), step("hand_over_object", object="bottle"),
        ], True, "执行前须经身份、权限和安全模块确认。")
    if any(word in normalized for word in ("去", "前往", "导航")):
        return make_plan("navigate", [step("navigate_to_named_location", location="user_provided_location")],
                         False, "地点必须由可信地点库解析。")
    return make_plan("clarify", [step("ask_user")], True, "任务不明确，请澄清，不要猜测。")


def validate_model_plan(candidate: Any) -> Dict[str, Any]:
    """校验模型 JSON，拒绝未知动作、对象、地点及异常字段。"""
    if isinstance(candidate, str):
        try:
            candidate = json.loads(candidate)
        except json.JSONDecodeError as exc:
            raise ValueError("模型输出必须是有效 JSON") from exc
    if not isinstance(candidate, dict) or candidate.get("version") != PLAN_VERSION:
        raise ValueError("不支持的计划格式")
    intent = candidate.get("intent")
    steps = candidate.get("steps")
    if intent not in ALLOWED_INTENTS or not isinstance(steps, list) or len(steps) > 16:
        raise ValueError("无效意图或步骤数量")
    safe_steps: List[Dict[str, Any]] = []
    for item in steps:
        if not isinstance(item, dict) or item.get("action") not in ALLOWED_ACTIONS:
            raise ValueError("计划包含未知动作")
        params = item.get("parameters", {})
        if not isinstance(params, dict) or len(params) > 8:
            raise ValueError("动作参数无效")
        obj = params.get("object")
        if obj is not None and obj not in KNOWN_OBJECTS:
            raise ValueError("未知物体类别")
        location = params.get("location")
        if location is not None and location not in KNOWN_LOCATIONS:
            raise ValueError("地点必须来自可信地点库")
        safe_steps.append({"action": item["action"], "parameters": params})
    if intent == "stop" and (len(safe_steps) != 1 or safe_steps[0]["action"] != "stop"):
        raise ValueError("停止计划只能包含 stop 动作")
    return make_plan(intent, safe_steps, bool(candidate.get("requires_confirmation", False)),
                     str(candidate.get("note", "")))


if __name__ == "__main__":
    print(json.dumps(plan_from_text(" ".join(sys.argv[1:])), ensure_ascii=False, indent=2))
