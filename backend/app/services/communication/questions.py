import asyncio
import json
from dataclasses import dataclass, field
from typing import Any, Optional

from app.core.config import get_settings
from app.models.events import new_id
from app.services.visualization import registry

INTENT_ALIASES = {"clarify": "explain", "relate": "compare", "check": "why"}

CANONICAL_INTENTS = ("why", "how", "what_if", "explain", "example", "repeat", "compare", "dont_understand", "custom")


def canonical_intent(intent: str) -> str:
    return INTENT_ALIASES.get(intent, intent)


@dataclass
class GeneratedQuestions:
    question_text: str
    suggestions: list[dict[str, str]] = field(default_factory=list)
    model: Optional[str] = None
    source: str = "template"


# Each template pair is (english, filipino). Taglish reuses the Filipino
# templates because they already keep scientific loanwords in English.
CONCEPT_TEMPLATES: dict[str, dict[str, list[tuple[str, str]]]] = {
    "ohms-law": {
        "what_if": [
            ("What happens to the current when resistance increases?", "Anong nangyayari sa koryente kapag tumaas ang resistance?"),
            ("What happens if resistance doubles while voltage stays the same?", "Anong nangyayari kung doble ang resistance habang pareho ang boltahe?"),
            ("What happens to the bulb brightness if voltage increases?", "Anong nangyayari sa liwanag ng bombilya kapag tumaas ang boltahe?"),
        ],
        "why": [
            ("Why does changing resistance change the current?", "Bakit nagbabago ang koryente kapag nagbago ang resistance?"),
            ("Why is voltage called the electrical pressure?", "Bakit tinatawag na electrical pressure ang boltahe?"),
        ],
        "how": [
            ("How does voltage push current through a resistor?", "Paano itinutulak ng boltahe ang koryente sa resistor?"),
            ("How is the current calculated from voltage and resistance?", "Paano kinakalkula ang koryente gamit ang boltahe at resistance?"),
        ],
        "explain": [
            ("Can you explain how Ohm's law works in this circuit?", "Maari mo bang ipaliwanag kung paano gumagana ang Batay ni Ohm sa sirkitong ito?"),
            ("Explain the difference between voltage, current and resistance.", "Ipaliwanag ang pagkakaiba ng boltahe, koryente at resistance."),
        ],
        "example": [
            ("Can you give an example of Ohm's law in a real device?", "Maari mo bang magbigay ng halimbawa ng Batay ni Ohm sa totoong device?"),
        ],
        "compare": [
            ("How does a high-resistance circuit compare to a low-resistance one?", "Impormal ang sirkitong may mataas na resistance kumpara sa mababa?"),
        ],
    },
    "projectile-motion": {
        "what_if": [
            ("What happens to the range when the launch angle increases?", "Anong nangyayari sa abot kapag tumaas ang anggulo ng paglulunsad?"),
            ("What happens if gravity were stronger?", "Anong nangyayari kung mas malakas ang grabidad?"),
        ],
        "why": [
            ("Why does a 45-degree angle usually give the longest range?", "Bakit karaniwang ang 45 na anggulo ang pinakamahabang abot?"),
            ("Why does gravity pull the projectile back down?", "Bakit hinuhugot pababa ng grabidad ang proyektil?"),
        ],
        "how": [
            ("How does the launch velocity affect the trajectory?", "Paano nakakaapekto ang bilis ng paglulunsad sa trajectory?"),
        ],
        "explain": [
            ("Can you explain the shape of the projectile's path?", "Maari mo bang ipaliwanag ang hugis ng daanan ng proyektil?"),
        ],
        "example": [
            ("Can you give an example of projectile motion in sports?", "Maari mo bang magbigay ng halimbawa ng projectile motion sa sports?"),
        ],
        "compare": [
            ("How does a steep launch compare to a flat launch?", "Impormal ang mataas na anggulo kumpara sa patag?"),
        ],
    },
    "newtons-laws": {
        "what_if": [
            ("What happens to acceleration when force increases and mass stays the same?", "Anong nangyayari sa akselerasyon kapag tumaas ang puwersa at pareho ang masa?"),
            ("What happens if friction is removed completely?", "Anong nangyayari kung alisin nang buo ang friction?"),
        ],
        "why": [
            ("Why does a heavier object need more force to move?", "Bakit kailangan ng mas malaking puwersa ang mas mabigat na bagay?"),
            ("Why does the block keep moving without any force?", "Bakit nagpapatuloy ang galaw ng block kahit walang puwersa?"),
        ],
        "how": [
            ("How does friction slow the block down?", "Paano pabagal ng friction ang block?"),
        ],
        "explain": [
            ("Can you explain Newton's three laws using this block?", "Maari mo bang ipaliwanag ang tatlong batay ni Newton gamit ang block na ito?"),
        ],
        "example": [
            ("Can you give an example of Newton's laws in everyday life?", "Maari mo bang magbigay ng halimbawa ng batay ni Newton sa pang-araw-araw?"),
        ],
        "compare": [
            ("How does pushing a heavy box compare to pushing a light one?", "Impormal ang pagtulak sa mabigat na kahon kumpara sa magaan?"),
        ],
    },
    "math-functions": {
        "what_if": [
            ("What happens to the parabola when coefficient a increases?", "Anong nangyayari sa parabola kapag tumaas ang coefficient a?"),
            ("What happens to the graph if c changes?", "Anong nangyayari sa graph kung magbabago ang c?"),
        ],
        "why": [
            ("Why does the vertex move when b changes?", "Bakit gumagalaw ang vertex kapag nagbago ang b?"),
            ("Why does a quadratic make a curve and not a straight line?", "Bakit kurbado ang quadratic at hindi tuwid na linya?"),
        ],
        "how": [
            ("How do the coefficients change the shape of the graph?", "Paano binabago ng mga coefficient ang hugis ng graph?"),
        ],
        "explain": [
            ("Can you explain what the roots of this function mean?", "Maari mo bang ipaliwanag ang kahulugan ng mga ugat ng punyong ito?"),
        ],
        "example": [
            ("Can you give an example of a quadratic function in real life?", "Maari mo bang magbigay ng halimbawa ng quadratic function sa totoong buhay?"),
        ],
        "compare": [
            ("How does a linear function compare to a quadratic one?", "Impormal ang linear function kumpara sa quadratic?"),
        ],
    },
    "sorting-algorithms": {
        "what_if": [
            ("What happens if we swap two elements that are already in order?", "Anong nangyayari kung palitan ang dalawang elemento na nakaayos na?"),
            ("What happens if the array is already sorted?", "Anong nangyayari kung nakaayos na ang array?"),
        ],
        "why": [
            ("Why does bubble sort need so many passes?", "Bakit kailangan ng maraming pass ang bubble sort?"),
            ("Why is comparison the most important step in sorting?", "Bakit ang paghahambing ang pinakamahalagang hakbang sa pagsasaayos?"),
        ],
        "how": [
            ("How does the algorithm decide which elements to swap?", "Paano tinutukoy ng algoritmo kung aling mga elemento ang papalitan?"),
        ],
        "explain": [
            ("Can you explain how this sorting algorithm works step by step?", "Maari mo bang ipaliwanag kung paano gumagana ang algoritmong ito hakbang sa hakbang?"),
        ],
        "example": [
            ("Can you give an example of sorting with a smaller array?", "Maari mo bang magbigay ng halimbawa ng pagsasaayos gamit ang mas maliit na array?"),
        ],
        "compare": [
            ("How does bubble sort compare to insertion sort?", "Impormal ang bubble sort kumpara sa insertion sort?"),
        ],
    },
}

GENERIC_TEMPLATES: dict[str, list[tuple[str, str]]] = {
    "why": [
        ("Why does {label} matter here?", "Bakit mahalaga ang {label} dito?"),
    ],
    "how": [
        ("How does {label} work in this visualization?", "Paano gumagana ang {label} sa visualization na ito?"),
    ],
    "what_if": [
        ("What happens if {label} changes?", "Anong nangyayari kung magbabago ang {label}?"),
    ],
    "explain": [
        ("Can you explain {label} to me?", "Maari mo bang ipaliwanag ang {label} sa akin?"),
    ],
    "example": [
        ("Can you give an example involving {label}?", "Maari mo bang magbigay ng halimbawa na may kaugnayan sa {label}?"),
    ],
    "repeat": [
        ("Can you repeat that, please?", "Maari mo bang ulitin iyan, pakiusap?"),
    ],
    "compare": [
        ("How does {label} compare to what we saw before?", "Impormal ang {label} kumpara sa nakita natin dati?"),
    ],
    "dont_understand": [
        ("I do not understand {label}. Can you explain it again?", "Hindi ko maintindihan ang {label}. Maari mo bang ipaliwanag ulit?"),
    ],
    "custom": [
        ("Tell me more about {label}.", "Magkwento nang higit tungkol sa {label}."),
    ],
}


def _label_for_language(visualization_id: Optional[str], element_id: Optional[str], language: str) -> Optional[str]:
    if not visualization_id or not element_id:
        return None
    definition = registry.get_visualization(visualization_id)
    if definition is None:
        return None
    element = registry.get_element(definition, element_id)
    if element is None:
        return None
    if language == "en":
        return element.label_en
    return element.label_tl


def template_suggestions(
    visualization_id: Optional[str],
    intent: str,
    element_label: Optional[str],
    language: str,
) -> list[str]:
    templates = CONCEPT_TEMPLATES.get(visualization_id or "", {}).get(intent) or []
    if not templates:
        templates = GENERIC_TEMPLATES.get(intent, [])
    label = element_label or ("this concept" if language == "en" else "concept na ito")
    index = 0 if language == "en" else 1
    results = []
    for template in templates:
        text = template[index].format(label=label)
        if text not in results:
            results.append(text)
    return results[:3]


def _llm_questions(
    intent: str,
    language: str,
    element_label: str,
    visualization_title: Optional[str],
    concept: Optional[str],
    params: dict[str, Any],
    lecture_context: str,
    keywords: list[str],
    custom_question: Optional[str],
) -> list[str]:
    settings = get_settings()
    if not settings.nvidia_api_key:
        return []
    from openai import OpenAI

    language_name = {"en": "English", "tl": "Filipino", "taglish": "Taglish (mixed English and Filipino)"}.get(language, language)
    system_prompt = (
        "You generate short classroom questions a student could ask their teacher about a science or math visualization. "
        f"Write in {language_name}. Keep scientific terms in English when there is no natural translation. "
        "Each question must be at most 30 words. Never answer the question yourself. "
        "Reply with strict JSON only, no markdown: {\"questions\": [\"...\", \"...\"]}. At most 3 questions."
    )
    context_block = f"Recent lecture: {lecture_context}" if lecture_context else "No lecture context available."
    keyword_block = f"Student keywords: {', '.join(keywords)}" if keywords else ""
    custom_block = f"The student wants to ask: {custom_question}" if custom_question else ""
    user_prompt = (
        f"Visualization: {visualization_title or 'none'}\n"
        f"Concept: {concept or 'unknown'}\n"
        f"Selected element: {element_label}\n"
        f"Current parameters: {params}\n"
        f"Communication intent: {intent}\n"
        f"{keyword_block}\n{custom_block}\n{context_block}\n"
        "Generate up to 3 relevant questions the student might ask."
    )
    try:
        client = OpenAI(
            api_key=settings.nvidia_api_key,
            base_url=settings.nvidia_base_url,
            timeout=settings.llm_timeout_seconds,
        )
        completion = client.chat.completions.create(
            model=settings.nvidia_chat_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=settings.question_max_tokens,
            temperature=0.3,
        )
        raw = (completion.choices[0].message.content or "").strip()
        if raw.startswith("```"):
            raw = raw.strip("`")
            if raw.lower().startswith("json"):
                raw = raw[4:]
        payload = json.loads(raw)
        questions = payload.get("questions", [])
        cleaned = []
        for item in questions:
            if not isinstance(item, str):
                continue
            text = item.strip()
            if 3 <= len(text) <= 300:
                cleaned.append(text)
        return cleaned[:3]
    except Exception:
        return []


async def generate_questions(
    intent: str,
    target_language: str,
    visualization_id: Optional[str] = None,
    element_id: Optional[str] = None,
    element_label: Optional[str] = None,
    params: Optional[dict[str, Any]] = None,
    keywords: Optional[list[str]] = None,
    lecture_context: Optional[str] = None,
    custom_question: Optional[str] = None,
) -> GeneratedQuestions:
    intent = canonical_intent(intent)
    if intent not in CANONICAL_INTENTS:
        intent = "explain"
    settings = get_settings()
    definition = registry.get_visualization(visualization_id) if visualization_id else None
    resolved_label = element_label or _label_for_language(visualization_id, element_id, target_language)
    templates = template_suggestions(visualization_id, intent, resolved_label, target_language)
    if intent == "custom" and custom_question:
        templates = [custom_question] + templates
    templates = templates[:3]

    concept = definition.concept if definition else None
    visualization_title = definition.title if definition else None
    needs_llm = (
        intent == "custom"
        or bool(keywords)
        or definition is None
        or not CONCEPT_TEMPLATES.get(visualization_id or "", {}).get(intent)
    )
    llm_questions: list[str] = []
    model_used: Optional[str] = None
    if needs_llm and settings.nvidia_api_key:
        llm_questions = await asyncio.to_thread(
            _llm_questions,
            intent,
            target_language,
            resolved_label or "the selected element",
            visualization_title,
            concept,
            params or {},
            lecture_context or "",
            keywords or [],
            custom_question,
        )
        if llm_questions:
            model_used = settings.nvidia_chat_model

    merged: list[dict[str, str]] = []
    seen: set[str] = set()
    for text in llm_questions:
        key = text.lower()
        if key not in seen:
            seen.add(key)
            merged.append({"text": text, "source": "llm"})
    for text in templates:
        key = text.lower()
        if key not in seen:
            seen.add(key)
            merged.append({"text": text, "source": "template"})
    merged = merged[:3]
    if not merged:
        merged = [{"text": "Can you explain this to me?", "source": "template"}]
    if llm_questions and templates:
        source = "hybrid"
    elif llm_questions:
        source = "llm"
    else:
        source = "template"
    return GeneratedQuestions(
        question_text=merged[0]["text"],
        suggestions=merged,
        model=model_used,
        source=source,
    )