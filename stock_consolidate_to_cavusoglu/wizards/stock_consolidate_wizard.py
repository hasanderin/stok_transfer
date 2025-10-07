# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError

class StockConsolidateWizard(models.TransientModel):
    _name = "stock.consolidate.wizard"
    _description = "Consolidate products to Çavuşoğlu via Internal Transfers"

    source_location_ids = fields.Many2many(
        "stock.location",
        string="Source Locations",
        help="Stocks will be moved from these locations.",
        required=True,
        domain=[("usage", "=", "internal")],
    )
    target_location_id = fields.Many2one(
        "stock.location",
        string="Target Location",
        required=True,
        domain=[("usage", "=", "internal")],
    )

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        Location = self.env["stock.location"].sudo()
        default_sources = ["WH/Stock", "100/REZV"]
        default_target = "WH/Stock/Çavuşoğlu Depo"
        source_ids = []
        for cname in default_sources:
            loc = Location.search([("complete_name", "=", cname), ("usage", "=", "internal")], limit=1)
            if loc:
                source_ids.append(loc.id)
        if source_ids:
            res["source_location_ids"] = [(6, 0, source_ids)]
        target = Location.search([("complete_name", "=", default_target), ("usage", "=", "internal")], limit=1)
        if target:
            res["target_location_id"] = target.id
        return res

    def action_consolidate(self):
        if not self.source_location_ids or not self.target_location_id:
            raise UserError(_("Please select locations."))
        PickingType = self.env["stock.picking.type"].search([("code", "=", "internal")], limit=1)
        if not PickingType:
            raise UserError(_("No internal picking type found."))
        Picking = self.env["stock.picking"]
        Move = self.env["stock.move"]
        Quant = self.env["stock.quant"]
        for src in self.source_location_ids:
            quants = Quant.search([("location_id", "=", src.id), ("quantity", ">", 0)])
            if not quants:
                continue
            picking = Picking.create({
                "picking_type_id": PickingType.id,
                "location_id": src.id,
                "location_dest_id": self.target_location_id.id,
                "origin": "Consolidation from %s" % src.complete_name,
            })
            for q in quants:
                Move.create({
                    "name": "Consolidation",
                    "product_id": q.product_id.id,
                    "product_uom_qty": q.quantity,
                    "product_uom": q.product_uom_id.id,
                    "location_id": src.id,
                    "location_dest_id": self.target_location_id.id,
                    "picking_id": picking.id,
                })
            picking.action_confirm()
            picking.action_assign()
            for ml in picking.move_line_ids:
                ml.qty_done = ml.product_uom_qty
            picking.button_validate()
