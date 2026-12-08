from domain import props
from runtime.errors import BusinessError
from tests.workroom import WorkroomCase


class PropTests(WorkroomCase):
    def test_import_sheet_never_counts_as_verified_measurement(self):
        data=props.card(self.conn,{"prop":"STENCIL","at":self.now})
        self.assertIsNone(data["verified"])
        self.assertEqual(data["receipts"][0]["provenance"],"supplier-sheet")

    def test_cm_fields_normalized_to_mm(self):
        measurement=props.measure(self.conn,self.measure)
        self.assertEqual(measurement["dimensions_mm"],[600,550,650])
        self.assertEqual(measurement["edition"],3)

    def test_future_observation_cannot_enter_current_solve(self):
        props.measure(self.conn,{**self.measure,"measured":self.now+30,"observed":self.now+40})
        self.assertEqual(props.verified(self.conn,"PLAIN-BOX",self.now)["edition"],2)
        self.assertEqual(props.verified(self.conn,"PLAIN-BOX",self.now+40)["edition"],3)

    def test_older_signed_reading_does_not_displace_newer_measurement(self):
        props.measure(self.conn,self.measure)
        with self.assertRaisesRegex(BusinessError,"newer floor"):
            props.measure(self.conn,{**self.measure,"expected":3,"measured":self.now-1})
        self.assertEqual(props.get(self.conn,"PLAIN-BOX")["revision"],3)

    def test_unmeasured_prop_cannot_return_to_ready(self):
        props.change_state(self.conn,{"prop":"STENCIL","expected":2,"state":"hold"})
        with self.assertRaisesRegex(BusinessError,"certified"):
            props.change_state(self.conn,{"prop":"STENCIL","expected":3,"state":"ready","at":self.now})
        self.assertEqual(props.get(self.conn,"STENCIL")["state"],"hold")

    def test_measurement_unit_cannot_be_inferred_from_number(self):
        with self.assertRaisesRegex(BusinessError,"metric"):
            props.measure(self.conn,{**self.measure,"scale":"in"})
        self.assertEqual(props.get(self.conn,"PLAIN-BOX")["revision"],2)

    def test_expired_floor_check_belongs_on_missing_specs_list(self):
        expired=props.missing_specs(self.conn,{"family":"post-desk","at":self.now+90*86400})
        ids={entry["prop"] for entry in expired["requires_floor_check"]}
        self.assertIn("PLAIN-BOX",ids)
        self.assertIn("STENCIL",ids)

    def test_supplier_measurement_drift_exposed_without_overwriting_floor_value(self):
        card={**self.measure,"provenance":"supplier-sheet","width":50,"grams":1600}
        props.measure(self.conn,card)
        checked=props.discrepancies(self.conn,{"prop":"PLAIN-BOX","at":self.now})
        self.assertEqual((checked["edition"],checked["catalogue_edition"]),(2,3))
        self.assertEqual(checked["status"],"dimensions_conflict")
        self.assertIn("grams",{row["field"] for row in checked["deviations"]})
