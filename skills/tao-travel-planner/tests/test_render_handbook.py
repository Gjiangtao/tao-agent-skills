import copy
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = SKILL_ROOT / "scripts" / "render_handbook.py"
FIXTURE = SKILL_ROOT / "tests" / "fixtures" / "valid-plan.json"
SPEC = importlib.util.spec_from_file_location("render_handbook", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class RenderHandbookTests(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads(FIXTURE.read_text(encoding="utf-8"))

    def test_theme_registry_has_six_scoped_adapters(self):
        themes = MODULE.discover_themes()
        self.assertEqual(set(themes), {
            "kimi-ticket",
            "kimi-journal",
            "kimi-terrain",
            "codex-atlas",
            "proof-night",
            "codex-ticket",
        })
        self.assertEqual(themes["kimi-ticket"]["status"], "default")
        self.assertEqual(
            {theme_id: theme["status"] for theme_id, theme in themes.items() if theme_id != "kimi-ticket"},
            {
                "kimi-journal": "stable",
                "kimi-terrain": "stable",
                "codex-atlas": "stable",
                "proof-night": "stable",
                "codex-ticket": "stable",
            },
        )
        self.assertEqual(themes["proof-night"]["label"], "夜间导航")
        for theme_id, theme in themes.items():
            self.assertIn(f'html[data-theme="{theme_id}"]', theme["css"])
            self.assertNotIn("<script", theme["css"].lower())

    def test_each_registered_theme_can_be_initial_theme(self):
        with tempfile.TemporaryDirectory() as directory:
            for theme_id in MODULE.discover_themes():
                output = Path(directory) / f"{theme_id}.html"
                result = MODULE.render_handbook(FIXTURE, output, theme_id)
                html = output.read_text(encoding="utf-8")
                self.assertEqual(result["theme"], theme_id)
                self.assertIn(f'data-theme="{theme_id}"', html)

            self.assertEqual(result["themes"], [
                "kimi-ticket",
                "kimi-journal",
                "kimi-terrain",
                "codex-atlas",
                "proof-night",
                "codex-ticket",
            ])

    def test_view_model_binds_points_to_existing_activities(self):
        view = MODULE.build_view_model(self.plan, {"score": 100, "warnings": []})
        museum = next(item for item in view["map"]["nodes"] if item["id"] == "attraction-museum")
        self.assertEqual(museum["activities"][0]["name"], "参观博物馆")
        self.assertEqual(museum["days"], [1])
        self.assertEqual(view["map"]["segments"][0]["status"], "verified")
        self.assertTrue(any(item["bridges_unlocated_stops"] for item in view["map"]["segments"]))

    def test_title_does_not_use_destination_specific_fallback(self):
        plan = copy.deepcopy(self.plan)
        plan["trip"]["title"] = None
        plan["trip"]["destinations"] = ["青海湖", "敦煌", "张掖"]
        view = MODULE.build_view_model(plan, {"score": 100, "warnings": []})
        self.assertEqual(view["trip"]["title"], "青海湖 · 敦煌 · 张掖")

    def test_view_model_exposes_daily_timeline_legs_and_backups(self):
        plan = copy.deepcopy(self.plan)
        plan["backups"] = [{"id": "backup-rain", "trigger": "weather", "action": "改去室内"}]
        plan["days"][0]["backup_ids"] = ["backup-rain"]
        view = MODULE.build_view_model(plan, {"score": 100, "warnings": []})
        first_day = view["days"][0]
        self.assertEqual(first_day["stops"][0]["name"], "抵达车站")
        self.assertEqual(first_day["legs"][0]["from_name"], "抵达车站")
        self.assertEqual(first_day["legs"][0]["travel_text"], "30m")
        self.assertEqual(first_day["backups"][0]["id"], "backup-rain")

    def test_view_model_exposes_daily_food_candidates_without_plotting_unlocated_places(self):
        plan = copy.deepcopy(self.plan)
        plan["entities"].append({
            "id": "restaurant-example",
            "name": "示例餐厅",
            "kind": "restaurant",
            "city": "示例市",
            "zone": "中心区",
            "address": "中心区1号",
            "latitude": None,
            "longitude": None,
            "priority": "recommended",
            "food_profile": {
                "cuisine": "地方菜",
                "dishes": ["招牌菜"],
                "price_per_person": {"range": [50, 80], "currency": "CNY"},
                "fit_tags": ["适合老人"],
                "reason": "顺路且方便停车",
            },
        })
        plan["days"][0]["food"] = {
            "coverage": "P1",
            "summary": "到达后再确认营业状态",
            "meals": [{
                "meal_type": "晚餐",
                "time": "18:30",
                "zone": "中心区",
                "status": "p1",
                "strategy": "优先选择酒店周边",
                "candidate_entity_ids": ["restaurant-example"],
            }],
        }
        view = MODULE.build_view_model(plan, {"score": 100, "warnings": []})
        food = view["days"][0]["food"]
        self.assertEqual(food["coverage"], "P1")
        self.assertEqual(food["meals"][0]["primary"]["name"], "示例餐厅")
        self.assertFalse(food["meals"][0]["primary"]["has_location"])
        self.assertNotIn("restaurant-example", {item["id"] for item in view["map"]["nodes"]})

    def test_view_model_exposes_daily_shooting_plan_and_global_media(self):
        plan = copy.deepcopy(self.plan)
        plan["media_production"] = {
            "title": "示例 Vlog",
            "format": "横屏 16:9",
            "devices": [{"id": "phone", "name": "手机", "role": "人物"}],
            "global_rules": ["先拍环境"],
            "days": [{
                "day": 1,
                "story_beat": "今天拍出发",
                "shooting_plan": [{
                    "id": "d1-start",
                    "stop_id": "station",
                    "time": "08:00",
                    "title": "出发空镜",
                    "note": "拍车门关闭",
                    "device": "手机",
                    "voiceover": "今天出发。",
                    "safety": ["停车后拍摄"],
                    "status": "planned"
                }],
                "safety": ["不拍车牌"]
            }]
        }
        view = MODULE.build_view_model(plan, {"score": 100, "warnings": []})
        self.assertEqual(view["media_production"]["title"], "示例 Vlog")
        self.assertEqual(view["days"][0]["shooting"]["story_beat"], "今天拍出发")
        self.assertEqual(view["days"][0]["shooting"]["shooting_plan"][0]["device"], "手机")

    def test_trip_mode_derives_reminders_and_checklist_from_plan_evidence(self):
        view = MODULE.build_view_model(self.plan, {"score": 100, "warnings": []})
        first_day = view["days"][0]
        reminder_text = "\n".join(item["text"] for item in first_day["trip_mode"]["reminders"])
        checklist = {item["label"] for item in first_day["trip_mode"]["checklist"]}
        self.assertIn("博物馆需官方预约", reminder_text)
        self.assertIn("身份证全员携带", checklist)
        self.assertIn("官方预约码已截图", checklist)
        self.assertIn("车辆检查已完成", checklist)

    def test_missing_coordinate_is_kept_in_schedule_but_not_plotted(self):
        plan = copy.deepcopy(self.plan)
        museum = next(item for item in plan["entities"] if item["id"] == "attraction-museum")
        museum["latitude"] = None
        museum["longitude"] = None
        view = MODULE.build_view_model(plan, {"score": 90, "warnings": []})
        self.assertNotIn("attraction-museum", {item["id"] for item in view["map"]["nodes"]})
        self.assertIn("参观博物馆", [stop["name"] for stop in plan["days"][0]["stops"]])

    def test_overlapping_points_are_spread_for_independent_click_targets(self):
        entities = [
            {"id": "one", "name": "一", "latitude": 40.0, "longitude": 94.0},
            {"id": "two", "name": "二", "latitude": 40.0, "longitude": 94.0},
        ]
        nodes = MODULE.project_nodes(entities)
        distance = ((nodes[0]["x"] - nodes[1]["x"]) ** 2 + (nodes[0]["y"] - nodes[1]["y"]) ** 2) ** 0.5
        self.assertGreaterEqual(distance, 35)
        self.assertEqual(nodes[0]["anchor_x"], nodes[1]["anchor_x"])

    def test_dense_cluster_keeps_every_click_target_separate(self):
        entities = [
            {"id": str(index), "name": str(index), "latitude": 40 + index * 0.001, "longitude": 94 + index * 0.001}
            for index in range(4)
        ]
        nodes = MODULE.project_nodes(entities)
        distances = [
            ((left["x"] - right["x"]) ** 2 + (left["y"] - right["y"]) ** 2) ** 0.5
            for position, left in enumerate(nodes)
            for right in nodes[position + 1 :]
        ]
        self.assertGreaterEqual(min(distances), 45)

    def test_render_is_self_contained_and_keeps_plan_version(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "handbook.html"
            result = MODULE.render_handbook(FIXTURE, output, "kimi-ticket")
            html = output.read_text(encoding="utf-8")
        self.assertEqual(result["plan_id"], self.plan["plan_id"])
        self.assertEqual(result["plan_version"], self.plan["plan_version"])
        self.assertIn('data-theme="kimi-ticket"', html)
        self.assertIn("mapViewport", html)
        self.assertIn("uri.amap.com", html)
        self.assertIn("api.map.baidu.com/direction", html)
        self.assertIn("maps.apple.com", html)
        self.assertIn("www.google.com/maps/dir", html)
        self.assertIn('name="description"', html)
        self.assertIn('id="placeDrawer" aria-hidden="true" aria-labelledby="drawerTitle" inert', html)
        self.assertNotIn("__VIEW_MODEL__", html)
        self.assertNotIn("__THEME_STYLES__", html)
        self.assertNotRegex(html, r"[—–]")

    def test_ticket_theme_uses_k3_shell_with_schedule_map_overview(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "handbook.html"
            MODULE.render_handbook(FIXTURE, output, "kimi-ticket")
            html = output.read_text(encoding="utf-8")
        self.assertIn('data-layout="k3-ticket-dashboard"', html)
        self.assertIn('id="views"', html)
        self.assertIn('data-view="overview"', html)
        self.assertIn('data-view="day"', html)
        self.assertIn('data-view="trip"', html)
        self.assertNotIn('data-view="poster"', html)
        self.assertIn('id="overviewGrid"', html)
        self.assertIn('id="dayIndex"', html)
        self.assertIn('id="mapViewport"', html)
        self.assertIn('data-view-panel="day"', html)
        self.assertIn('data-view-panel="trip"', html)
        self.assertIn('id="tripFood"', html)
        self.assertIn('function renderTripFood(day)', html)
        self.assertIn('function tripMealForDay(day)', html)
        self.assertNotIn('data-view-panel="poster"', html)
        self.assertIn('id="tripNow"', html)
        self.assertIn('id="tripShooting"', html)
        self.assertIn('id="tripShooting" aria-label="当天拍摄计划" hidden', html)
        self.assertIn('tao-shooting-checklist:${DATA.plan.id}:v${DATA.plan.version}', html)
        self.assertIn('tao-shooting-references:', html)
        self.assertIn('本地参考照片', html)
        self.assertIn('shooting-lightbox', html)
        self.assertIn('Vlog设定', html)
        self.assertIn('media.opening?.voiceover', html)
        self.assertIn('function renderFoodBlock(day)', html)
        self.assertIn('id="dailySide"', html)
        self.assertNotIn('id="posterView"', html)
        self.assertNotIn('renderPoster', html)
        self.assertNotIn('printOverview', html)
        self.assertNotIn("该视图将在下一阶段接入", html)
        self.assertNotIn('<section class="hero">', html)

    def test_map_exposes_type_and_route_legends_with_clickable_labels(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "handbook.html"
            MODULE.render_handbook(FIXTURE, output, "kimi-ticket")
            html = output.read_text(encoding="utf-8")
        self.assertIn('class="overview-legend" aria-label="地图图例"', html)
        self.assertIn('class="legend-group" aria-label="地点类型"', html)
        self.assertIn('class="legend-group" aria-label="路线状态"', html)
        self.assertIn('.map-node .node-copy { pointer-events: auto;', html)
        self.assertIn('class: `map-node kind-${node.kind || "other"} priority-${node.priority || "recommended"} status-${status}`', html)

    def test_map_nodes_render_order_and_shared_selection_contract(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "handbook.html"
            MODULE.render_handbook(FIXTURE, output, "kimi-ticket")
            html = output.read_text(encoding="utf-8")
        self.assertIn('function nodeOrder(node)', html)
        self.assertIn('class: "node-sequence"', html)
        self.assertIn('function updateSelectionUI()', html)
        self.assertIn('item.classList.toggle("is-active"', html)

    def test_trip_mode_uses_current_progress_workbench_and_preview_day_parameter(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "handbook.html"
            MODULE.render_handbook(FIXTURE, output, "kimi-ticket")
            html = output.read_text(encoding="utf-8")
        self.assertIn('grid-template-columns: minmax(0, 5fr) minmax(280px, 3fr)', html)
        self.assertIn('id="tripReminders"', html)
        self.assertIn('id="tripModeChip"', html)
        self.assertIn('searchParams.get("day")', html)
        self.assertIn('searchParams.get("at")', html)
        self.assertIn('当前行程进度', html)

    def test_detail_modules_use_single_switchable_panel(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "handbook.html"
            MODULE.render_handbook(FIXTURE, output, "kimi-ticket")
            html = output.read_text(encoding="utf-8")
        self.assertIn('.details-index { display: grid;', html)
        self.assertIn('.details-panel { margin-top:', html)
        self.assertIn('role: "tablist"', html)
        self.assertIn('role: "tabpanel"', html)
        self.assertIn('class: "detail-tab"', html)
        self.assertNotIn('class: "detail-card"', html)

    def test_unknown_theme_falls_back_without_breaking_render(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "handbook.html"
            result = MODULE.render_handbook(FIXTURE, output, "missing-theme")
        self.assertEqual(result["theme"], "kimi-ticket")


if __name__ == "__main__":
    unittest.main()
