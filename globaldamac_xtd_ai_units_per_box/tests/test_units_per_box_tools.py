# Copyright 2026 Xtendoo (https://xtendoo.es)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import Command
from odoo.tests import tagged
from odoo.tests.common import new_test_user

from odoo.addons.xtd_ai.tests.common import AI_GROUPS, XtdAiCase

GROUPS = (
    AI_GROUPS
    + ",sales_team.group_sale_salesman,stock.group_stock_user"
    + ",account.group_account_invoice"
)


@tagged("post_install", "-at_install")
class TestUnitsPerBoxTools(XtdAiCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.agent_user = new_test_user(env, "gd_box_user", groups=GROUPS)
        cls.partner = env["res.partner"].create({"name": "Cliente Cajas SL"})
        cls.boxed = env["product.product"].create(
            {
                "name": "Producto Caja",
                "default_code": "GDBOX",
                "list_price": 10.0,
                "units_per_box": 12.0,
            }
        )
        cls.loose = env["product.product"].create(
            {"name": "Producto Suelto", "default_code": "GDLOOSE", "list_price": 5.0}
        )
        cls.ai_run = cls.start_run(cls, cls.agent_user)[0]

    def sc(self, name, args):
        result = self.call(self.agent_user, self.ai_run, name, args)
        return result["structuredContent"]

    def _line(self, items, product):
        return next(r for r in items if r["product"]["id"] == product.id)

    # -- products -------------------------------------------------------
    def test_search_products_has_units_per_box(self):
        res = self.sc("search_products", {"query": "Producto "})
        by_id = {r["id"]: r for r in res["data"]["items"]}
        self.assertEqual(by_id[self.boxed.id]["units_per_box"], 12.0)
        self.assertEqual(by_id[self.loose.id]["units_per_box"], 1.0)

    # -- sales ----------------------------------------------------------
    def make_order(self):
        return self.env["sale.order"].create(
            {
                "partner_id": self.partner.id,
                "user_id": self.agent_user.id,
                "order_line": [
                    Command.create(
                        {
                            "product_id": self.boxed.id,
                            "product_uom_qty": 36.0,
                            "box_quantity": 3.0,
                        }
                    ),
                    Command.create(
                        {"product_id": self.loose.id, "product_uom_qty": 4.0}
                    ),
                ],
            }
        )

    def test_get_sale_order_lines_have_boxes(self):
        order = self.make_order()
        res = self.sc("get_sale_order", {"order": str(order.id)})
        lines = res["data"]["lines"]
        boxed = self._line(lines, self.boxed)
        self.assertEqual(boxed["units_per_box"], 12.0)
        self.assertEqual(boxed["boxes"], 3.0)
        self.assertEqual(boxed["quantity"], 36.0)
        loose = self._line(lines, self.loose)
        self.assertIsNone(loose["boxes"])

    def test_boxes_derived_when_not_stored(self):
        """A line created without the form (box_quantity = 0) still reports boxes."""
        order = self.make_order()
        order.order_line.filtered(
            lambda line: line.product_id == self.boxed
        ).box_quantity = 0.0
        res = self.sc("get_sale_order", {"order": str(order.id)})
        self.assertEqual(self._line(res["data"]["lines"], self.boxed)["boxes"], 3.0)

    def test_agent_created_line_computes_boxes(self):
        order = self.env["sale.order"].create({"partner_id": self.partner.id})
        line = (
            self.env["sale.order.line"]
            .with_context(xtd_ai_run=self.ai_run.id)
            .create(
                {
                    "order_id": order.id,
                    "product_id": self.boxed.id,
                    "product_uom_qty": 24.0,
                }
            )
        )
        self.assertEqual(line.box_quantity, 2.0)

    def test_quotation_preview_has_boxes(self):
        env = self.tool_env(self.agent_user, self.ai_run)
        toolbox = env["xtd.ai.toolbox.sale"]
        preview = toolbox._xtd_ai_quotation_preview(
            {
                "partner": str(self.partner.id),
                "lines": [
                    {"product": str(self.boxed.id), "quantity": 24},
                    {"product": str(self.loose.id), "quantity": 3},
                ],
            }
        )
        boxed, loose = preview["lines"]
        self.assertEqual(boxed["units_per_box"], 12.0)
        self.assertEqual(boxed["boxes"], 2.0)
        self.assertIsNone(loose["boxes"])

    # -- pickings -------------------------------------------------------
    def test_get_picking_moves_have_boxes(self):
        picking_type = self.env["stock.picking.type"].search(
            [("code", "=", "outgoing"), ("company_id", "=", self.company.id)],
            limit=1,
        )
        picking = self.env["stock.picking"].create(
            {
                "partner_id": self.partner.id,
                "picking_type_id": picking_type.id,
                "location_id": picking_type.default_location_src_id.id,
                "location_dest_id": self.env.ref("stock.stock_location_customers").id,
                "move_ids": [
                    Command.create(
                        {
                            "product_id": self.boxed.id,
                            "product_uom_qty": 48.0,
                            "box_quantity": 4.0,
                            "location_id": picking_type.default_location_src_id.id,
                            "location_dest_id": self.env.ref(
                                "stock.stock_location_customers"
                            ).id,
                        }
                    )
                ],
            }
        )
        res = self.sc("get_picking", {"picking_id": picking.id})
        move = res["data"]["moves"]["items"][0]
        self.assertEqual(move["units_per_box"], 12.0)
        self.assertEqual(move["boxes"], 4.0)

    # -- invoices -------------------------------------------------------
    def make_invoice(self):
        return self.env["account.move"].create(
            {
                "move_type": "out_invoice",
                "partner_id": self.partner.id,
                "invoice_date": "2026-07-31",
                "invoice_line_ids": [
                    Command.create(
                        {
                            "product_id": self.boxed.id,
                            "quantity": 60.0,
                            "price_unit": 10.0,
                            "box_quantity": 5.0,
                        }
                    ),
                    Command.create(
                        {"product_id": self.loose.id, "quantity": 2.0, "price_unit": 5}
                    ),
                ],
            }
        )

    def test_get_invoice_lines_have_boxes(self):
        move = self.make_invoice()
        res = self.sc("get_invoice", {"invoice_id": move.id})
        lines = res["data"]["lines"]["items"]
        boxed = self._line(lines, self.boxed)
        self.assertEqual(boxed["units_per_box"], 12.0)
        self.assertEqual(boxed["boxes"], 5.0)
        self.assertIsNone(self._line(lines, self.loose)["boxes"])

    def test_search_invoice_lines_have_boxes(self):
        move = self.make_invoice()
        res = self.sc(
            "search_invoice_lines", {"product": str(self.boxed.id), "limit": 5}
        )
        row = next(r for r in res["data"]["items"] if r["invoice"]["id"] == move.id)
        self.assertEqual(row["boxes"], 5.0)
        self.assertEqual(row["units_per_box"], 12.0)
