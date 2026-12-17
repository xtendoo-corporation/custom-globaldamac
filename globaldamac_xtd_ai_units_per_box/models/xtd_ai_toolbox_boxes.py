# Copyright 2026 Xtendoo (https://xtendoo.es)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).
"""Añade Uds/Caja y Cajas a lo que el agente IA lee de pedidos, albaranes y facturas.

Los métodos ``tool_*`` se sobrescriben SIN decorador: el registro de herramientas
conserva la declaración original (nombre, esquema, permisos) y la pasarela llama
por nombre al método más derivado.
"""

from odoo import api, models


class XtdAiToolboxBoxes(models.AbstractModel):
    _inherit = "xtd.ai.toolbox"

    @api.model
    def _gd_box_values(self, record, qty):
        """``{"units_per_box", "boxes"}`` de una línea.

        ``boxes`` es el valor guardado en la línea y, si no lo hay (líneas creadas
        sin formulario), cantidad / uds por caja. Es ``None`` si el producto no se
        vende por cajas (uds/caja <= 1).
        """
        upb = record.units_per_box or 0.0
        if upb <= 1.0:
            return {"units_per_box": upb or None, "boxes": None}
        boxes = record.box_quantity or (qty / upb)
        return {"units_per_box": upb, "boxes": round(boxes, 4)}

    @api.model
    def _gd_enrich(self, rows, records, qty_field):
        """Añade los datos de cajas a ``rows`` (dicts con ``id``) por id de línea."""
        by_id = {r.id: r for r in records}
        for row in rows or []:
            record = by_id.get(row.get("id"))
            if record is not None:
                row.update(self._gd_box_values(record, record[qty_field]))


class XtdAiToolboxSaleBoxes(models.AbstractModel):
    _inherit = "xtd.ai.toolbox.sale"

    def tool_get_sale_order(self, args):
        result = super().tool_get_sale_order(args)
        self._gd_enrich(
            result["data"].get("lines"), result["records"].order_line, "product_uom_qty"
        )
        return result

    def _xtd_ai_preview_lines(self, order, resolved):
        rows = super()._xtd_ai_preview_lines(order, resolved)
        lines = order.order_line
        for row, line in zip(rows, lines, strict=False):
            row.update(self._gd_box_values(line, line.product_uom_qty))
        return rows


class XtdAiToolboxStockBoxes(models.AbstractModel):
    _inherit = "xtd.ai.toolbox.stock"

    def tool_get_picking(self, args):
        result = super().tool_get_picking(args)
        self._gd_enrich(
            result["data"]["moves"]["items"], result["records"].move_ids, "product_uom_qty"
        )
        return result


class XtdAiToolboxAccountBoxes(models.AbstractModel):
    _inherit = "xtd.ai.toolbox.account"

    def tool_get_invoice(self, args):
        result = super().tool_get_invoice(args)
        self._gd_enrich(
            result["data"]["lines"]["items"],
            result["records"].invoice_line_ids,
            "quantity",
        )
        return result

    def tool_search_invoice_lines(self, args):
        result = super().tool_search_invoice_lines(args)
        self._gd_enrich(result["data"]["items"], result["records"], "quantity")
        return result


class XtdAiToolboxCommonBoxes(models.AbstractModel):
    _inherit = "xtd.ai.toolbox.common"

    def tool_search_products(self, args):
        """Uds/Caja del producto: permite pasar de cajas a unidades al crear líneas."""
        result = super().tool_search_products(args)
        by_id = {p.id: p for p in result["records"]}
        for row in result["data"]["items"]:
            product = by_id.get(row["id"])
            if product is not None:
                row["units_per_box"] = product.units_per_box or None
        return result
