"""Tests for mastery classification and report sections."""

from warframe_profile.model.data import Inventory, ItemData
from warframe_profile.model.mastery import _item_source, analyze_mastery, build_mastery_report

_ITEM = {
    "uniqueName": "/Lotus/Weapons/Tenno/LongGuns/PrimeCedo/PrimeCedoWeapon",
    "name": "Cedo Prime",
    "category": "Primary",
    "masterable": True,
    "components": [],
    "tags": [],
}
_BLUEPRINT = "/Lotus/Types/Recipes/Weapons/CedoPrimeBlueprint"
_MATERIAL = "/Lotus/Types/Items/MiscItems/OrokinCell"
_MATERIAL_ITEM = {
    "uniqueName": _MATERIAL,
    "name": "Orokin Cell",
    "category": "Resources",
    "masterable": False,
}

_KDRIVE_ITEM = {
    "uniqueName": (
        "/Lotus/Types/Vehicles/Hoverboard/HoverboardParts/PartComponents/"
        "HoverboardSolarisA/HoverboardSolarisADeck"
    ),
    "name": "Bad Baby",
    "category": "Misc",
    "type": "K-Drive Component",
    "masterable": True,
    "components": [],
    "tags": [],
}


def _db(recipes: dict | None = None, items: list[dict] | None = None) -> ItemData:
    recipes = recipes or {}
    items = items or [_ITEM]
    raw = {"items": items, "recipes": recipes, "dict": {}}
    return ItemData.from_raw(raw)


def _analyze(inventory: dict, recipes: dict | None = None, items: list[dict] | None = None):
    item_data = _db(recipes, items)
    return analyze_mastery(item_data, Inventory(inventory, item_data))


def _report(inventory: dict, recipes: dict | None = None, items: list[dict] | None = None):
    item_data = _db(recipes, items)
    return build_mastery_report(item_data, Inventory(inventory, item_data))


def _recipe() -> dict:
    return {
        _BLUEPRINT: {
            "resultType": _ITEM["uniqueName"],
            "ingredients": [{"ItemType": _MATERIAL, "ItemCount": 3}],
            "num": 1,
            "consumeOnUse": True,
        }
    }


def test_owned_zero_xp_item_is_unmastered_owned():
    inventory = {"LongGuns": [{"ItemType": _ITEM["uniqueName"], "XP": 0}]}

    total, mastered, ready, owned_blueprints, missing, in_progress = _analyze(inventory)

    assert total == 1
    assert mastered == 0
    assert ready == []
    assert owned_blueprints == []
    assert missing == []
    assert [item["name"] for item, _ in in_progress] == ["Cedo Prime"]


def test_inventory_owned_item_is_excluded_from_missing_parts():
    report = _report(
        {"MiscItems": [{"ItemType": _ITEM["uniqueName"], "ItemCount": 1}]},
        _recipe(),
        [_ITEM, _MATERIAL_ITEM],
    )

    assert [row.name for row in report.sections[0].rows] == ["Cedo Prime"]
    assert report.sections[2].rows == []


def test_unowned_item_without_blueprint_is_missing_blueprints():
    total, mastered, ready, owned_blueprints, missing, in_progress = _analyze({})

    assert total == 1
    assert mastered == 0
    assert ready == []
    assert in_progress == []
    assert owned_blueprints == []
    assert [item["name"] for item, _ in missing] == ["Cedo Prime"]


def test_unowned_item_with_blueprint_only_is_owned_blueprints():
    inventory = {"Recipes": [{"ItemType": _BLUEPRINT, "ItemCount": 1}]}

    _, _, ready, owned_blueprints, missing, _ = _analyze(
        inventory, _recipe(), [_ITEM, _MATERIAL_ITEM]
    )

    assert ready == []
    assert missing == []
    assert [item["name"] for item, _ in owned_blueprints] == ["Cedo Prime"]


def test_unowned_item_with_all_blueprints_and_materials_is_ready():
    inventory = {
        "Recipes": [{"ItemType": _BLUEPRINT, "ItemCount": 1}],
        "MiscItems": [{"ItemType": _MATERIAL, "ItemCount": 3}],
    }

    _, _, ready, owned_blueprints, missing, _ = _analyze(
        inventory, _recipe(), [_ITEM, _MATERIAL_ITEM]
    )

    assert [item["name"] for item, _ in ready] == ["Cedo Prime"]
    assert owned_blueprints == []
    assert missing == []


def test_report_lists_missing_materials_for_owned_blueprints():
    report = _report(
        {"Recipes": [{"ItemType": _BLUEPRINT, "ItemCount": 1}]},
        _recipe(),
        [_ITEM, _MATERIAL_ITEM],
    )

    assert len(report.material_totals) == 1
    total = report.material_totals[0]
    assert total.material == "Orokin Cell"
    assert total.needed == 3
    assert total.owned == 0
    assert total.missing == 3
    assert [row.name for row in report.blueprint_owned_rows] == ["Cedo Prime"]
    assert [row.name for row in report.sections[1].rows] == []


def test_report_excludes_items_with_missing_components_from_ready_material_list():
    component = {
        "uniqueName": "/Lotus/Types/Weapons/CedoPrimeComponent",
        "name": "Cedo Prime Receiver",
        "category": "Primary",
    }
    recipe = _recipe()
    recipe[_BLUEPRINT]["ingredients"].append({"ItemType": component["uniqueName"], "ItemCount": 1})
    report = _report(
        {"Recipes": [{"ItemType": _BLUEPRINT, "ItemCount": 1}]},
        recipe,
        [_ITEM, _MATERIAL_ITEM, component],
    )

    assert report.blueprint_owned_rows == []
    assert report.material_totals == []


def test_invasion_resources_are_aggregated_as_farmable_materials():
    fieldron = {
        "uniqueName": "/Lotus/Types/Items/Research/EnergyComponent",
        "name": "Fieldron",
        "category": "Resources",
        "_source": "resources",
    }
    fieldron_blueprint = "/Lotus/Types/Items/Research/EnergyComponentBlueprint"
    recipes = _recipe()
    recipes[_BLUEPRINT]["ingredients"].append({"ItemType": fieldron["uniqueName"], "ItemCount": 2})
    recipes[fieldron_blueprint] = {
        "resultType": fieldron["uniqueName"],
        "ingredients": [{"ItemType": _MATERIAL, "ItemCount": 10}],
        "num": 1,
        "consumeOnUse": True,
    }
    report = _report(
        {"Recipes": [{"ItemType": _BLUEPRINT, "ItemCount": 1}]},
        recipes,
        [_ITEM, _MATERIAL_ITEM, fieldron],
    )

    totals = {row.material: row for row in report.material_totals}
    assert totals["Fieldron"].needed == 2
    assert totals["Fieldron"].owned == 0
    assert totals["Fieldron"].missing == 2
    assert "Fieldron Blueprint" not in totals


def test_forma_is_aggregated_as_a_farmable_material():
    forma = {
        "uniqueName": "/Lotus/Types/Items/MiscItems/Forma",
        "name": "Forma",
        "category": "Misc",
        "_source": "resources",
    }
    forma_blueprint = "/Lotus/Types/Recipes/Components/FormaBlueprint"
    recipes = _recipe()
    recipes[_BLUEPRINT]["ingredients"].append({"ItemType": forma["uniqueName"], "ItemCount": 1})
    recipes[forma_blueprint] = {
        "resultType": forma["uniqueName"],
        "ingredients": [{"ItemType": _MATERIAL, "ItemCount": 10}],
        "num": 1,
        "consumeOnUse": True,
    }

    report = _report(
        {"Recipes": [{"ItemType": _BLUEPRINT, "ItemCount": 1}]},
        recipes,
        [_ITEM, _MATERIAL_ITEM, forma],
    )

    totals = {row.material: row for row in report.material_totals}
    assert totals["Forma"].needed == 1
    assert totals["Forma"].owned == 0
    assert totals["Forma"].missing == 1
    assert "Forma Blueprint" not in totals


def test_report_aggregates_shared_material_needs_across_ready_items():
    second_item = {
        **_ITEM,
        "uniqueName": "/Lotus/Weapons/Tenno/LongGuns/Second/Second",
        "name": "Second Weapon",
    }
    second_blueprint = "/Lotus/Types/Recipes/Weapons/SecondBlueprint"
    recipes = {
        **_recipe(),
        second_blueprint: {
            "resultType": second_item["uniqueName"],
            "ingredients": [{"ItemType": _MATERIAL, "ItemCount": 3}],
            "num": 1,
            "consumeOnUse": True,
        },
    }
    inventory = {
        "Recipes": [
            {"ItemType": _BLUEPRINT, "ItemCount": 1},
            {"ItemType": second_blueprint, "ItemCount": 1},
        ],
        "MiscItems": [{"ItemType": _MATERIAL, "ItemCount": 4}],
    }

    report = _report(inventory, recipes, [_ITEM, second_item, _MATERIAL_ITEM])

    assert {row.name for row in report.sections[1].rows} == {"Cedo Prime", "Second Weapon"}
    assert len(report.material_totals) == 1
    total = report.material_totals[0]
    assert total.material == "Orokin Cell"
    assert total.needed == 6
    assert total.owned == 4
    assert total.missing == 2


def test_report_sections_use_new_names_and_order():
    inventory = {"LongGuns": [{"ItemType": _ITEM["uniqueName"], "XP": 0}]}

    report = _report(inventory)

    assert [section.header for section in report.sections] == [
        "UNMASTERED OWNED ITEMS",
        "READY TO BUILD",
        "MISSING PARTS",
    ]
    assert [row.name for row in report.sections[0].rows] == ["Cedo Prime"]


def test_item_sources_use_specific_farm_routes_before_generic_market_fallbacks():
    assert (
        _item_source(
            {
                "name": "Saryn",
                "uniqueName": "/Lotus/Powersuits/Saryn/Saryn",
                "category": "Warframes",
                "bpCost": 35_000,
                "marketCost": 225,
            }
        )
        == "Kela De Thaym (Sedna)"
    )
    assert (
        _item_source(
            {
                "name": "Braton Vandal",
                "uniqueName": "/Lotus/Weapons/Tenno/Rifle/VIPRifle",
                "category": "Primary",
            }
        )
        == "Elite Sanctuary Onslaught"
    )
    assert (
        _item_source(
            {
                "name": "Hek",
                "uniqueName": "/Lotus/Weapons/Tenno/Shotgun/QuadShotgun",
                "category": "Primary",
                "bpCost": 25_000,
            }
        )
        == "Market Blueprint (Credits)"
    )
    assert (
        _item_source(
            {
                "name": "Nautilus",
                "uniqueName": "/Lotus/Types/Sentinels/SentinelPowersuits/Nautilus",
                "category": "Sentinels",
            }
        )
        == "Railjack (Corpus Proxima)"
    )
    assert (
        _item_source(
            {
                "name": "Moa Weapon",
                "uniqueName": "/Lotus/Types/Friendly/Pets/MoaPets/MoaWeapon",
                "category": "Primary",
            }
        )
        == "Fortuna (Solaris)"
    )
    assert (
        _item_source(
            {
                "name": "Moa Head",
                "uniqueName": "/Lotus/Types/Friendly/Pets/MoaPets/MoaPetHead",
                "category": "Pets",
            }
        )
        == "Legs (Fortuna)"
    )


def test_loose_modular_component_is_not_owned():
    inventory = {"MiscItems": [{"ItemType": _KDRIVE_ITEM["uniqueName"], "ItemCount": 1}]}

    _, _, ready, owned_blueprints, missing, in_progress = _analyze(inventory, items=[_KDRIVE_ITEM])

    assert ready == []
    assert in_progress == []
    assert owned_blueprints == []
    assert [item["name"] for item, _ in missing] == ["Bad Baby"]


def test_modular_component_with_blueprint_is_owned_blueprints():
    blueprint = f"{_KDRIVE_ITEM['uniqueName']}Blueprint"
    recipes = {
        blueprint: {
            "resultType": _KDRIVE_ITEM["uniqueName"],
            "ingredients": [],
            "num": 1,
            "consumeOnUse": True,
        }
    }
    inventory = {
        "MiscItems": [{"ItemType": _KDRIVE_ITEM["uniqueName"], "ItemCount": 1}],
        "Recipes": [{"ItemType": blueprint, "ItemCount": 1}],
    }

    _, _, ready, owned_blueprints, missing, in_progress = _analyze(
        inventory, recipes, [_KDRIVE_ITEM]
    )

    assert ready == []
    assert in_progress == []
    assert missing == []
    assert [item["name"] for item, _ in owned_blueprints] == ["Bad Baby"]


def test_assembled_modular_parts_count_as_owned():
    inventory = {
        "Hoverboards": [
            {
                "ItemType": "/Lotus/Types/Vehicles/Hoverboard/HoverboardSuit",
                "ModularParts": [_KDRIVE_ITEM["uniqueName"]],
            }
        ]
    }

    _, _, ready, owned_blueprints, missing, in_progress = _analyze(inventory, items=[_KDRIVE_ITEM])

    assert ready == []
    assert missing == []
    assert owned_blueprints == []
    assert [item["name"] for item, _ in in_progress] == ["Bad Baby"]
