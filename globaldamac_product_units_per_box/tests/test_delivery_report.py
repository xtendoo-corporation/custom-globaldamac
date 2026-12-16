from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestDeliveryReportBoxes(TransactionCase):
    def test_done_delivery_slip_renders_boxes(self):
        product = self.env["product.product"].create({
            "name": "Producto caja", "is_storable": True, "units_per_box": 12.0,
        })
        picking = self.env["stock.picking"].create({
            "partner_id": self.env["res.partner"].create({"name": "Cliente"}).id,
            "picking_type_id": self.env.ref("stock.picking_type_out").id,
            "location_id": self.env.ref("stock.stock_location_stock").id,
            "location_dest_id": self.env.ref("stock.stock_location_customers").id,
            "move_ids": [(0, 0, {
                "product_id": product.id, "product_uom_qty": 24.0,
                "location_id": self.env.ref("stock.stock_location_stock").id,
                "location_dest_id": self.env.ref("stock.stock_location_customers").id,
            })],
        })
        picking.action_confirm()
        picking.move_ids.quantity = 24.0
        picking.move_ids.picked = True
        picking.button_validate()
        self.assertEqual(picking.state, "done")
        agg = picking.move_line_ids._get_aggregated_product_quantities()
        values = list(agg.values())[0]
        self.assertEqual(values["units_per_box"], 12.0)
        self.assertEqual(values["box_quantity"], 2.0)
        html = self.env["ir.actions.report"]._render_qweb_html(
            "stock.report_deliveryslip", picking.ids)[0]
        self.assertTrue(html)
