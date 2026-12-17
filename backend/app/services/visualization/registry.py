from dataclasses import dataclass, field
from typing import Any, Optional

from app.core.errors import ValidationError

ALL_INTENTS = ["why", "how", "what_if", "explain", "example", "repeat", "compare", "dont_understand", "custom"]


@dataclass(frozen=True)
class VizParameter:
    name: str
    type: str
    default: Any
    label_en: str
    label_tl: str
    min: Optional[float] = None
    max: Optional[float] = None
    step: Optional[float] = None
    unit: Optional[str] = None
    options: Optional[tuple[str, ...]] = None


@dataclass(frozen=True)
class VizElement:
    id: str
    label_en: str
    label_tl: str
    element_type: str
    description_en: str = ""
    description_tl: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    selectable: bool = True


@dataclass(frozen=True)
class VizDefinition:
    id: str
    title: str
    title_tl: str
    description: str
    description_tl: str
    concept: str
    subject: str
    engine: str
    concept_tags: tuple[str, ...]
    params: tuple[VizParameter, ...]
    elements: tuple[VizElement, ...]
    supported_intents: tuple[str, ...] = tuple(ALL_INTENTS)
    terminology: dict[str, tuple[str, ...]] = field(default_factory=dict)


OHMS_LAW = VizDefinition(
    id="ohms-law",
    title="Ohm's Law Circuit",
    title_tl="Sirkit ng Batay ni Ohm",
    description="Interactive circuit showing voltage, current and resistance with the formula V = I x R.",
    description_tl="Interaktibong sirkit na nagpapakita ng boltahe, koryente at resistance gamit ang V = I x R.",
    concept="electricalResistance",
    subject="physics",
    engine="jsxgraph",
    concept_tags=("ohms_law", "electricity", "circuits"),
    params=(
        VizParameter(name="voltage", type="number", default=5, min=0, max=24, step=0.5, unit="V", label_en="Voltage", label_tl="Boltahe"),
        VizParameter(name="resistance", type="number", default=100, min=1, max=1000, step=1, unit="ohm", label_en="Resistance", label_tl="Resistance"),
    ),
    elements=(
        VizElement(id="battery", label_en="Battery", label_tl="Baterya", element_type="component", description_en="Source of voltage (electrical pressure).", description_tl="Pinagmumulan ng boltahe", metadata={"role": "source"}),
        VizElement(id="resistor", label_en="Resistor", label_tl="Resistor", element_type="component", description_en="Opposition to electric current.", description_tl="Pagharang sa daloy ng koryente.", metadata={"role": "opposition"}),
        VizElement(id="ammeter", label_en="Ammeter", label_tl="Ameter", element_type="component", description_en="Measures the current flowing in the circuit.", description_tl="Sinusukat ang koryente sa sirkit.", metadata={"role": "meter"}),
        VizElement(id="current", label_en="Current", label_tl="Koryente", element_type="parameter", description_en="Flow of electric charge, I = V / R.", description_tl="Daloy ng electric charge, I = V / R.", metadata={"role": "flow"}),
        VizElement(id="wires", label_en="Wires", label_tl="Mga Kawad", element_type="component", description_en="Conducting path for the current.", description_tl="Daanan ng koryente.", metadata={"role": "path"}),
    ),
    terminology={
        "en": ("voltage", "current", "resistance", "circuit", "battery", "ohm", "ampere"),
        "tl": ("boltahe", "koryente", "resistance", "sirkit", "baterya", "ohm"),
    },
)

PROJECTILE_MOTION = VizDefinition(
    id="projectile-motion",
    title="Projectile Motion",
    title_tl="Galaw ng Proyektil",
    description="Trajectory of a launched object with angle, velocity, range and flight time.",
    description_tl="Trajectory ng inilabas na bagay kasama ang anggulo, bilis, abot at oras ng lipad.",
    concept="projectileMotion",
    subject="physics",
    engine="jsxgraph",
    concept_tags=("projectile_motion", "motion", "trajectories"),
    params=(
        VizParameter(name="angle", type="number", default=45, min=0, max=90, step=1, unit="deg", label_en="Launch angle", label_tl="Anggulo ng paglulunsad"),
        VizParameter(name="velocity", type="number", default=20, min=1, max=100, step=1, unit="m/s", label_en="Initial velocity", label_tl="Unang bilis"),
        VizParameter(name="gravity", type="number", default=9.8, min=1, max=25, step=0.1, unit="m/s2", label_en="Gravity", label_tl="Grabidad"),
    ),
    elements=(
        VizElement(id="projectile", label_en="Projectile", label_tl="Proyektil", element_type="component", description_en="The object in motion.", description_tl="Ang bagay na gumagalaw.", metadata={"role": "object"}),
        VizElement(id="trajectory", label_en="Trajectory", label_tl="Trajectory", element_type="region", description_en="Parabolic path of the projectile.", description_tl="Parabolic na daanan ng proyektil.", metadata={"role": "path"}),
        VizElement(id="angle", label_en="Launch angle", label_tl="Anggulo", element_type="parameter", description_en="Angle above the horizontal at launch.", description_tl="Anggulo mula sa pahalang.", metadata={"role": "angle"}),
        VizElement(id="range", label_en="Range", label_tl="Abot", element_type="parameter", description_en="Horizontal distance travelled.", description_tl="Distansyang naabot sa pahalang.", metadata={"role": "distance"}),
        VizElement(id="landingPoint", label_en="Landing point", label_tl="Punto ng paglapag", element_type="node", description_en="Where the projectile returns to ground level.", description_tl="Kung saan bumabalik sa lupa ang proyektil.", metadata={"role": "landing"}),
        VizElement(id="velocityVector", label_en="Velocity vector", label_tl="Bilis na vector", element_type="node", description_en="Speed and direction of motion.", description_tl="Bilis at direksyon ng galaw.", metadata={"role": "vector"}),
    ),
    terminology={
        "en": ("projectile", "trajectory", "angle", "range", "velocity", "gravity", "parabola"),
        "tl": ("proyektil", "trajectory", "anggulo", "abot", "bilis", "grabidad"),
    },
)

NEWTONS_LAWS = VizDefinition(
    id="newtons-laws",
    title="Newton's Laws",
    title_tl="Mga Batay ni Newton",
    description="Force, mass and acceleration on a block with optional friction.",
    description_tl="Puwersa, masa at akselerasyon sa isang block na may opsyonal na friction.",
    concept="newtonsLaws",
    subject="physics",
    engine="jsxgraph",
    concept_tags=("newtons_laws", "forces", "motion"),
    params=(
        VizParameter(name="mass", type="number", default=10, min=0.1, max=50, step=0.5, unit="kg", label_en="Mass", label_tl="Masa"),
        VizParameter(name="force", type="number", default=100, min=0, max=500, step=5, unit="N", label_en="Applied force", label_tl="Puwersang ibinibigay"),
        VizParameter(name="friction", type="number", default=0, min=0, max=1, step=0.05, label_en="Friction coefficient", label_tl="Coefficient ng friction"),
    ),
    elements=(
        VizElement(id="block", label_en="Block", label_tl="Block", element_type="component", description_en="Object with mass.", description_tl="Bagay na may masa.", metadata={"role": "object"}),
        VizElement(id="mass", label_en="Mass", label_tl="Masa", element_type="parameter", description_en="Amount of matter in the block.", description_tl="Dami ng materya sa block.", metadata={"role": "mass"}),
        VizElement(id="forceArrow", label_en="Applied force", label_tl="Puwersa", element_type="node", description_en="Push or pull acting on the block.", description_tl="Tulak o hila sa block.", metadata={"role": "force"}),
        VizElement(id="friction", label_en="Friction", label_tl="Friction", element_type="component", description_en="Force opposing the motion.", description_tl="Puwersang humaharang sa galaw.", metadata={"role": "opposition"}),
        VizElement(id="acceleration", label_en="Acceleration", label_tl="Akselerasyon", element_type="parameter", description_en="Rate of change of velocity, a = F / m.", description_tl="Bilis ng pagbabago ng bilis, a = F / m.", metadata={"role": "result"}),
        VizElement(id="netForce", label_en="Net force", label_tl="Net na puwersa", element_type="parameter", description_en="Sum of all forces acting on the block.", description_tl="Kabuan ng lahat ng puwersa.", metadata={"role": "result"}),
    ),
    terminology={
        "en": ("force", "mass", "acceleration", "friction", "inertia", "newton"),
        "tl": ("puwersa", "masa", "akselerasyon", "friction", "innersya"),
    },
)

MATH_FUNCTIONS = VizDefinition(
    id="math-functions",
    title="Mathematical Functions",
    title_tl="Mga Punyong Matematikal",
    description="Graph of a function with adjustable type and coefficients.",
    description_tl="Graph ng isang punyon na may naaangkop na uri at coefficients.",
    concept="mathematicalFunctions",
    subject="math",
    engine="jsxgraph",
    concept_tags=("mathematical_functions", "graphs", "algebra"),
    params=(
        VizParameter(name="functionType", type="enum", default="quadratic", options=("linear", "quadratic", "sine", "cubic"), label_en="Function type", label_tl="Uri ng punyon"),
        VizParameter(name="a", type="number", default=1, min=-10, max=10, step=0.5, label_en="Coefficient a", label_tl="Coefficient a"),
        VizParameter(name="b", type="number", default=1, min=-10, max=10, step=0.5, label_en="Coefficient b", label_tl="Coefficient b"),
        VizParameter(name="c", type="number", default=0, min=-10, max=10, step=0.5, label_en="Coefficient c", label_tl="Coefficient c"),
    ),
    elements=(
        VizElement(id="curve", label_en="Curve", label_tl="Kurba", element_type="region", description_en="The graph of the function.", description_tl="Ang graph ng punyon.", metadata={"role": "graph"}),
        VizElement(id="coefficientA", label_en="Coefficient a", label_tl="Coefficient a", element_type="parameter", description_en="Controls slope or quadratic curvature.", description_tl="Nakaaapekto sa slope o kurba.", metadata={"role": "coefficient", "name": "a"}),
        VizElement(id="coefficientB", label_en="Coefficient b", label_tl="Coefficient b", element_type="parameter", description_en="Controls linear term.", description_tl="Nakaaapekto sa linear term.", metadata={"role": "coefficient", "name": "b"}),
        VizElement(id="coefficientC", label_en="Coefficient c", label_tl="Coefficient c", element_type="parameter", description_en="Controls quadratic vertical offset.", description_tl="Nakaaapekto sa taas ng quadratic curve.", metadata={"role": "coefficient", "name": "c"}),
        VizElement(id="vertex", label_en="Vertex", label_tl="Vertex", element_type="node", description_en="Highest or lowest point of the parabola.", description_tl="Pinakamataas o pinakamababang punto.", metadata={"role": "point"}),
        VizElement(id="roots", label_en="Roots", label_tl="Mga ugat", element_type="node", description_en="Points where the function equals zero.", description_tl="Mga punto kung saan ang punyon ay zero.", metadata={"role": "point"}),
        VizElement(id="yIntercept", label_en="Y-intercept", label_tl="Y-intercept", element_type="node", description_en="Where the curve crosses the y-axis.", description_tl="Kung saan tinatahak ng kurba ang y-axis.", metadata={"role": "point"}),
        VizElement(id="axes", label_en="Axes", label_tl="Mga axis", element_type="component", description_en="Coordinate axes of the graph.", description_tl="Mga axis ng graph.", metadata={"role": "frame"}),
    ),
    terminology={
        "en": ("function", "quadratic", "parabola", "slope", "intercept", "vertex", "root", "graph"),
        "tl": ("punyon", "quadratic", "parabola", "slope", "intercept", "ugat", "graph"),
    },
)

SORTING_ALGORITHMS = VizDefinition(
    id="sorting-algorithms",
    title="Sorting Algorithms",
    title_tl="Mga Algoritmo sa Pagsasaayos",
    description="Bar visualization of a sorting algorithm with comparisons and swaps.",
    description_tl="Bar visualization ng isang sorting algorithm kasama ang comparisons at swaps.",
    concept="sortingAlgorithms",
    subject="cs",
    engine="canvas",
    concept_tags=("sorting_algorithms", "algorithms", "computer_science"),
    params=(
        VizParameter(name="algorithm", type="enum", default="bubble", options=("bubble", "insertion", "selection", "quick"), label_en="Algorithm", label_tl="Algoritmo"),
        VizParameter(name="arraySize", type="integer", default=8, min=4, max=12, step=1, label_en="Array size", label_tl="Sukat ng array"),
    ),
    elements=(
        VizElement(id="bars", label_en="Array bars", label_tl="Mga bar ng array", element_type="component", description_en="Each bar is one array element.", description_tl="Bawat bar ay isang elemento ng array.", metadata={"role": "data"}),
        VizElement(id="comparison", label_en="Comparison", label_tl="Paghahambing", element_type="node", description_en="Two elements being compared.", description_tl="Dalawang elemento na iniuugnay.", metadata={"role": "action"}),
        VizElement(id="swap", label_en="Swap", label_tl="Palitan", element_type="node", description_en="Two elements exchanging positions.", description_tl="Magkpalitan ng posisyon.", metadata={"role": "action"}),
        VizElement(id="sortedRegion", label_en="Sorted region", label_tl="Nakaayos na bahagi", element_type="region", description_en="Part of the array already in order.", description_tl="Bahagi ng array na nakaayos na.", metadata={"role": "state"}),
    ),
    terminology={
        "en": ("sorting", "algorithm", "comparison", "swap", "array", "element", "complexity"),
        "tl": ("pagsasaayos", "algoritmo", "paghahambing", "palitan", "array", "elemento"),
    },
)

VISUALIZATIONS: dict[str, VizDefinition] = {
    definition.id: definition
    for definition in (OHMS_LAW, PROJECTILE_MOTION, NEWTONS_LAWS, MATH_FUNCTIONS, SORTING_ALGORITHMS)
}

CONCEPT_TO_VISUALIZATION = {
    "electricalResistance": "ohms-law",
    "ohms_law": "ohms-law",
    "projectileMotion": "projectile-motion",
    "projectile_motion": "projectile-motion",
    "newtonsLaws": "newtons-laws",
    "newtons_laws": "newtons-laws",
    "mathematicalFunctions": "math-functions",
    "mathematical_functions": "math-functions",
    "sortingAlgorithms": "sorting-algorithms",
    "sorting_algorithms": "sorting-algorithms",
}


def list_visualizations() -> list[VizDefinition]:
    return list(VISUALIZATIONS.values())


def get_visualization(visualization_id: str) -> Optional[VizDefinition]:
    return VISUALIZATIONS.get(visualization_id)


def visualization_for_concept(concept: str) -> Optional[VizDefinition]:
    visualization_id = CONCEPT_TO_VISUALIZATION.get(concept)
    if visualization_id:
        return VISUALIZATIONS.get(visualization_id)
    for definition in VISUALIZATIONS.values():
        if definition.concept == concept:
            return definition
    return None


def validate_params(definition: VizDefinition, params: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Strict validation. Missing parameters get their default. Raises ValidationError with details."""
    known = {p.name: p for p in definition.params}
    resolved: dict[str, Any] = {}
    defaults_applied: list[str] = []
    errors: list[dict[str, Any]] = []
    for key, value in params.items():
        if key not in known:
            errors.append({"field": key, "message": f"Unknown parameter '{key}' for visualization '{definition.id}'."})
    for name, spec in known.items():
        if name in params:
            value = params[name]
        else:
            value = spec.default
            defaults_applied.append(name)
        error = _check_parameter(name, spec, value)
        if error:
            errors.append(error)
        else:
            resolved[name] = value
    if errors:
        raise ValidationError(f"Invalid parameters for visualization '{definition.id}'.", {"errors": errors})
    return resolved, defaults_applied


def _check_parameter(name: str, spec: VizParameter, value: Any) -> Optional[dict[str, Any]]:
    if spec.type in ("number", "integer"):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return {"field": name, "message": f"Parameter '{name}' must be a number."}
        if spec.type == "integer" and not float(value).is_integer():
            return {"field": name, "message": f"Parameter '{name}' must be an integer."}
        if spec.min is not None and value < spec.min:
            return {"field": name, "message": f"Parameter '{name}' must be >= {spec.min}."}
        if spec.max is not None and value > spec.max:
            return {"field": name, "message": f"Parameter '{name}' must be <= {spec.max}."}
        return None
    if spec.type == "boolean":
        if not isinstance(value, bool):
            return {"field": name, "message": f"Parameter '{name}' must be a boolean."}
        return None
    if spec.type == "enum":
        if value not in (spec.options or ()):
            options = ", ".join(spec.options or ())
            return {"field": name, "message": f"Parameter '{name}' must be one of: {options}."}
        return None
    return {"field": name, "message": f"Parameter '{name}' has unsupported type '{spec.type}'."}


def coerce_params(definition: VizDefinition, params: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Lenient coercion for LLM-generated configs: numeric strings, clamping, unknown keys dropped.

    The result is then passed through validate_params for a final strict check.
    """
    known = {p.name: p for p in definition.params}
    adjustments: list[str] = []
    resolved: dict[str, Any] = {}
    for key, value in params.items():
        spec = known.get(key)
        if spec is None:
            adjustments.append(f"Dropped unknown parameter '{key}'.")
            continue
        if spec.type in ("number", "integer") and isinstance(value, str):
            try:
                value = float(value)
                if spec.type == "integer":
                    value = int(round(value))
                adjustments.append(f"Coerced '{key}' from string to number.")
            except ValueError:
                adjustments.append(f"Dropped non-numeric value for '{key}'.")
                continue
        if spec.type in ("number", "integer") and isinstance(value, (int, float)) and not isinstance(value, bool):
            if spec.min is not None and value < spec.min:
                value = spec.min
                adjustments.append(f"Clamped '{key}' to minimum {spec.min}.")
            if spec.max is not None and value > spec.max:
                value = spec.max
                adjustments.append(f"Clamped '{key}' to maximum {spec.max}.")
            if spec.type == "integer":
                value = int(round(value))
        if spec.type == "enum" and isinstance(value, str):
            lowered = value.strip().lower().replace(" ", "_").replace("-", "_")
            if lowered in (spec.options or ()):
                value = lowered
                adjustments.append(f"Normalized '{key}' to '{value}'.")
            elif value not in (spec.options or ()):
                adjustments.append(f"Dropped invalid value '{value}' for '{key}'; default will apply.")
                continue
        resolved[key] = value
    validated, defaults_applied = validate_params(definition, resolved)
    return validated, adjustments + defaults_applied


def get_element(definition: VizDefinition, element_id: str) -> Optional[VizElement]:
    for element in definition.elements:
        if element.id == element_id:
            return element
    return None
