# Copyright 2026 Xtendoo (https://xtendoo.es)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from copy import deepcopy

from odoo import models


# En 18.0 ``tax_totals`` ya no trae ``formatted_*``: los importes se formatean en la
# plantilla. Se invierte todo valor numerico cuya clave sea un importe.
def _is_amount_key(key):
    return key.endswith(("_amount", "_amount_currency"))


class AccountMove(models.Model):
    _inherit = "account.move"

    def _get_report_sign(self):
        """Signo con el que se imprimen cantidades e importes de producto.

        Rectificativas: -1 (se imprimen en negativo). Resto: 1.
        Solo afecta a la impresion, los datos guardados no cambian.
        """
        self.ensure_one()
        return -1 if self.move_type in ("out_refund", "in_refund") else 1

    def _get_report_tax_totals(self):
        """``tax_totals`` listo para imprimir, con el signo del documento."""
        self.ensure_one()
        totals = self.tax_totals or {}
        if not totals or self._get_report_sign() > 0:
            return totals
        totals = deepcopy(totals)
        self._negate_tax_totals(totals)
        return totals

    def _negate_tax_totals(self, node):
        if isinstance(node, list):
            for item in node:
                self._negate_tax_totals(item)
        elif isinstance(node, dict):
            for key, value in node.items():
                if isinstance(value, (list, dict)):
                    self._negate_tax_totals(value)
                elif (
                    _is_amount_key(key)
                    and isinstance(value, (int, float))
                    and not isinstance(value, bool)
                    and value
                ):
                    node[key] = -value
