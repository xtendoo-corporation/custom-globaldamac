# Copyright 2026 Xtendoo (https://xtendoo.es)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import Command
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestAutoBoxes(TransactionCase):
    """Con solo unidades, Uds/Caja y Cajas se calculan solos en todo el flujo."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Cliente cajas"})
        cls.boxed = cls.env["product.product"].create(
            {
                "name": "Producto caja",
                "is_storable": True,
                "invoice_policy": "order",
                "list_price": 10.0,
                "units_per_box": 12.0,
            }
        )
        cls.loose = cls.env["product.product"].create(
            {
                "name": "Producto suelto",
                "is_storable": True,
                "invoice_policy": "order",
                "list_price": 5.0,
            }
        )

    def _order(self, qty=24.0):
        return self.env["sale.order"].create(
            {
                "partner_id": self.partner.id,
                "order_line": [
                    Command.create({"product_id": self.boxed.id, "product_uom_qty": qty}),
                    Command.create({"product_id": self.loose.id, "product_uom_qty": 3.0}),
                ],
            }
        )

    def test_sale_line_boxes_from_units_only(self):
        order = self._order()
        boxed, loose = order.order_line
        self.assertEqual(boxed.units_per_box, 12.0)
        self.assertEqual(boxed.box_quantity, 2.0)
        self.assertEqual(loose.box_quantity, 0.0)

    def test_sale_line_boxes_follow_units_on_write(self):
        boxed = self._order().order_line[0]
        boxed.product_uom_qty = 60.0
        self.assertEqual(boxed.box_quantity, 5.0)

    def test_explicit_boxes_are_respected_on_create(self):
        order = self.env["sale.order"].create(
            {
                "partner_id": self.partner.id,
                "order_line": [
                    Command.create(
                        {
                            "product_id": self.boxed.id,
                            "product_uom_qty": 24.0,
                            "box_quantity": 2.0,
                        }
                    )
                ],
            }
        )
        self.assertEqual(order.order_line.box_quantity, 2.0)

    def test_flow_sale_to_picking_to_invoice(self):
        order = self._order()
        order.action_confirm()
        move = order.picking_ids.move_ids.filtered(
            lambda m: m.product_id == self.boxed
        )
        self.assertEqual(move.units_per_box, 12.0)
        self.assertEqual(move.box_quantity, 2.0)
        invoice = order._create_invoices()
        line = invoice.invoice_line_ids.filtered(lambda i: i.product_id == self.boxed)
        self.assertEqual(line.units_per_box, 12.0)
        self.assertEqual(line.box_quantity, 2.0)
        line.quantity = 36.0
        self.assertEqual(line.box_quantity, 3.0)
