import json
import unittest
from pathlib import Path
from src.services.form_preview_service import render_schema_to_html

class TestPage3Page4Sync(unittest.TestCase):
    def test_schema_page3_page4(self):
        schema_path = Path("src/form-template/schema_pain_record.json")
        with open(schema_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        pages = {p["page_number"]: p for p in data["pages"]}
        
        # Check Page 3
        p3 = pages[3]
        sec_names = [s["component"] for s in p3["sections"]]
        self.assertIn("pain_onset_history", sec_names)
        self.assertIn("pain_descriptors_grid", sec_names)
        self.assertIn("pain_appearance_and_intensity", sec_names)
        self.assertIn("aggravating_factors_grid", sec_names)

        # Check Page 3 section 2 descriptors (12 checkboxes, no duplicate array)
        sec2 = next(s for s in p3["sections"] if s["component"] == "pain_descriptors_grid")
        desc_ids = [f["id"] for f in sec2["fields"]]
        self.assertEqual(len(desc_ids), 12)
        for d in ["beating", "crushed", "burning", "tingling", "stabbing", "radiating", "cramps", "electric_shock", "scratching", "clenching", "slenderness", "pins_and_needles"]:
            self.assertIn(d, desc_ids)
            f_obj = next(f for f in sec2["fields"] if f["id"] == d)
            self.assertEqual(f_obj["type"], "checkbox")

        # Check Page 3 section 3 min/max fields
        sec3 = next(s for s in p3["sections"] if s["component"] == "pain_appearance_and_intensity")
        field_ids = [f["id"] for f in sec3["fields"]]
        self.assertIn("continuous_pain_min", field_ids)
        self.assertIn("continuous_pain_max", field_ids)
        self.assertIn("intermittent_pain_min", field_ids)
        self.assertIn("intermittent_pain_max", field_ids)
        self.assertIn("pain_by_crisis_min", field_ids)
        self.assertIn("pain_by_crisis_max", field_ids)
        self.assertIn("provocated_cause", field_ids)
        self.assertIn("spontaneous_daytime", field_ids)

        # Check Page 3 section 4 factors (16 checkboxes, no duplicate array)
        sec4 = next(s for s in p3["sections"] if s["component"] == "aggravating_factors_grid")
        factor_ids = [f["id"] for f in sec4["fields"]]
        self.assertEqual(len(factor_ids), 16)
        for expected in ["mechanical", "movement", "walking", "distance", "positional", "standing", "lying", "sitting", "skin_contact", "simple_contact", "local_cold", "local_heat", "other_factors", "fatigue", "stress", "others"]:
            self.assertIn(expected, factor_ids)

        # Check Page 4 (14 impact items)
        p4 = pages[4]
        sec_p4 = p4["sections"][0]
        p4_ids = [it["id"] for it in sec_p4["fields"]]
        self.assertEqual(len(p4_ids), 14)
        for exp in ["family_activities", "personal_leisure", "social_relations", "work", "character_irritability", "cognitive_concentration", "sleep", "mood", "loss_of_body_function", "loss_of_autonomy", "loss_of_social_participation", "patient_environment", "work_conditions_aggravate", "financial_compensation"]:
            self.assertIn(exp, p4_ids)

    def test_preview_html_service_page3_page4(self):
        schema_path = Path("src/form-template/schema_pain_record.json")
        with open(schema_path, "r", encoding="utf-8") as f:
            schema = json.load(f)

        sample_data = {
            "inp_start_date": "01/01/2026",
            "inp_continuous_pain_min": "2",
            "inp_continuous_pain_max": "8",
            "chk_continuous_pain": True,
            "chk_burning": True,
            "chk_mechanical": True,
            "inp_family_activities": "Hạn chế làm việc nhà",
            "chk_family_activities": True
        }
        html = render_schema_to_html(schema, sample_data)
        self.assertIn("01/01/2026", html)
        self.assertIn("Hạn chế làm việc nhà", html)
        self.assertIn("BỆNH SỬ ĐAU", html)
        self.assertIn("CUỘC SỐNG HÀNG NGÀY", html)

    def test_renderer_js_file_contains_all_fields(self):
        js_path = Path("src/static/js/pain_record_renderer.js")
        with open(js_path, "r", encoding="utf-8") as f:
            js_content = f.read()

        # Check page 3 inputs
        for field in ["continuous_pain_min", "continuous_pain_max", "intermittent_pain_min", "intermittent_pain_max", "pain_by_crisis_min", "pain_by_crisis_max", "provocated_cause", "spontaneous_daytime", "type_of_activity"]:
            self.assertIn(field, js_content, f"Missing {field} in JS renderer")

        # Check page 3 checkboxes
        for chk in ["suddenly", "spontaneously", "progressive", "trigger", "beating", "crushed", "burning", "mechanical", "movement", "walking", "distance", "positional", "standing", "lying", "sitting", "skin_contact", "simple_contact", "local_cold", "local_heat", "other_factors", "fatigue", "stress", "others"]:
            self.assertIn(chk, js_content, f"Missing {chk} in JS renderer")

        # Check page 4 inputs
        for f4 in ["family_activities", "personal_leisure", "social_relations", "work", "character_irritability", "cognitive_concentration", "sleep", "mood", "loss_of_body_function", "loss_of_autonomy", "loss_of_social_participation", "patient_environment", "work_conditions_aggravate", "financial_compensation"]:
            self.assertIn(f4, js_content, f"Missing {f4} in JS renderer")

if __name__ == "__main__":
    unittest.main()
