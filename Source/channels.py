# SPDX-License-Identifier: GPL-3.0-or-later
"""动作容器。适用 Blender 5.2 的 Action 和 Slot 接口。"""

import bpy
from bpy_extras import anim_utils


def ensure_action(owner, name=None):
    ad = owner.animation_data_create()
    if ad.action is None:
        ad.action = bpy.data.actions.new(name or ("合绘  ⁄  " + owner.name))
    if ad.action_slot is None:
        ad.action_slot = ad.action.slots.new(id_type=owner.id_type, name=owner.name)
    return (ad.action, ad.action_slot)


def channelbag(owner, create=False):
    ad = owner.animation_data
    if create:
        return anim_utils.action_ensure_channelbag_for_slot(*ensure_action(owner))
    if ad and ad.action and ad.action_slot:
        return anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)


def fcurves(owner):
    bag = channelbag(owner)
    return [] if bag is None else list(bag.fcurves)
