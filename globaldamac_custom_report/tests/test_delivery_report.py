from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestDeliveryReport(TransactionCase):
    def test_title_not_duplicated(self):
        partner = self.env["res.partner"].create({"name": "Cliente test"})
        picking = self.env["stock.picking"].create({
            "partner_id": partner.id,
            "picking_type_id": self.env.ref("stock.picking_type_out").id,
            "location_id": self.env.ref("stock.stock_location_stock").id,
            "location_dest_id": self.env.ref("stock.stock_location_customers").id,
            "origin": "VTA/TEST/0001",
        })
        html = self.env["ir.actions.report"]._render_qweb_html(
            "stock.report_deliveryslip", picking.ids)[0].decode()
        self.assertIn("Albarán VTA/TEST/0001", html)
        self.assertNotIn("Albarán de entrega", html)
