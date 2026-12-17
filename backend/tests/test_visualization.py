import pytest

from app.core.errors import ValidationError
from app.services.visualization import registry

EXPECTED_IDS = {"ohms-law", "projectile-motion", "newtons-laws", "math-functions", "sorting-algorithms"}


def test_catalog_contains_all_visualizations(client) -> None:
    response = client.get("/api/visualizations")
    assert response.status_code == 200
    body = response.json()
    assert {v["id"] for v in body["visualizations"]} == EXPECTED_IDS
    for visualization in body["visualizations"]:
        assert visualization["title"] and visualization["titleTl"]
        assert visualization["description"] and visualization["descriptionTl"]
        assert visualization["concept"] and visualization["subject"]
        assert visualization["engine"] in ("jsxgraph", "svg", "canvas")
        assert visualization["params"] and visualization["elements"]
        assert visualization["supportedIntents"]
        assert "en" in visualization["terminology"] and "tl" in visualization["terminology"]


def test_catalog_elements_have_bilingual_labels(client) -> None:
    response = client.get("/api/visualizations")
    for visualization in response.json()["visualizations"]:
        for element in visualization["elements"]:
            assert element["labelEn"] and element["labelTl"]
            assert element["elementType"] in ("component", "parameter", "region", "node")
            assert isinstance(element["selectable"], bool)


def test_config_defaults_and_selection(client) -> None:
    response = client.post(
        "/api/visualizations/config",
        json={"visualizationId": "ohms-law", "params": {"voltage": 5}, "elementId": "resistor", "language": "tl"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["visualizationId"] == "ohms-law"
    assert body["concept"] == "electricalResistance"
    assert body["parameters"] == {"voltage": 5, "resistance": 100}
    assert body["defaultsApplied"] == ["resistance"]
    assert body["selectedElement"]["id"] == "resistor"
    assert body["selectedElement"]["label"] == "Resistor"
    assert len(body["selectableElements"]) >= 3


def test_config_rejects_out_of_range(client) -> None:
    response = client.post("/api/visualizations/config", json={"visualizationId": "ohms-law", "params": {"voltage": 999}})
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["details"]


def test_config_rejects_unknown_parameter(client) -> None:
    response = client.post("/api/visualizations/config", json={"visualizationId": "ohms-law", "params": {"flux": 3}})
    assert response.status_code == 422


def test_config_rejects_wrong_type(client) -> None:
    response = client.post("/api/visualizations/config", json={"visualizationId": "sorting-algorithms", "params": {"algorithm": "merge"}})
    assert response.status_code == 422


def test_config_rejects_unknown_element(client) -> None:
    response = client.post("/api/visualizations/config", json={"visualizationId": "ohms-law", "params": {}, "elementId": "capacitor"})
    assert response.status_code == 422


def test_config_unknown_visualization_404(client) -> None:
    response = client.post("/api/visualizations/config", json={"visualizationId": "nope", "params": {}})
    assert response.status_code == 404


def test_strict_validate_raises_with_details() -> None:
    definition = registry.get_visualization("projectile-motion")
    with pytest.raises(ValidationError) as exc_info:
        registry.validate_params(definition, {"angle": 200})
    assert exc_info.value.details["errors"][0]["field"] == "angle"


def test_coerce_clamps_and_drops() -> None:
    definition = registry.get_visualization("ohms-law")
    resolved, adjustments = registry.coerce_params(definition, {"voltage": "7.5", "resistance": 5000, "junk": True})
    assert resolved["voltage"] == 7.5
    assert resolved["resistance"] == 1000
    assert len(adjustments) == 3
    resolved2, _ = registry.coerce_params(definition, {})
    assert resolved2 == {"voltage": 5, "resistance": 100}


def test_enum_coercion() -> None:
    definition = registry.get_visualization("math-functions")
    resolved, adjustments = registry.coerce_params(definition, {"functionType": "Linear"})
    assert resolved["functionType"] == "linear"
    assert adjustments


def test_integer_parameter_rejects_floats() -> None:
    definition = registry.get_visualization("sorting-algorithms")
    with pytest.raises(ValidationError):
        registry.validate_params(definition, {"arraySize": 8.5})


def test_context_updated_after_config(client) -> None:
    client.post("/api/visualizations/config", json={"visualizationId": "newtons-laws", "params": {"mass": 5}, "elementId": "block"})
    response = client.get("/api/context")
    body = response.json()
    assert body["activeVisualization"]["visualizationId"] == "newtons-laws"
    assert body["selectedElement"]["elementId"] == "block"