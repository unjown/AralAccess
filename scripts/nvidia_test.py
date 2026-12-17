"""Verify the NVIDIA API key: list models, run chat completions, test translation prompts.

Requires NVIDIA_API_KEY in the environment. Usage: backend\\.venv\\Scripts\\python.exe scripts\\nvidia_test.py
"""
import os
import sys
import time

from openai import OpenAI

PREFERRED_MODELS = [
    "nvidia/nemotron-3.5-bolt-e4b",
    "qwen/qwen4-35b-a3b",
    "z-ai/glm-5.3-flash",
]

PROMPTS = [
    ("en->fil", "Translate into Filipino. Output only the translation: Good morning class. Today we will learn about Ohm's law."),
    ("fil->en", "Translate into English. Output only the translation: Magandang umaga sa inyong lahat. Ngayon aral natin ang Ohm's law."),
    ("taglish->en", "Translate this Taglish sentence into clear English. Output only the translation: Pwede mo ba akong tulungan sa voltage calculation?"),
]


def main() -> None:
    api_key = os.environ.get("NVIDIA_API_KEY", "")
    if not api_key:
        raise SystemExit("NVIDIA_API_KEY is not set")
    client = OpenAI(api_key=api_key, base_url="https://integrate.api.nvidia.com/v1")

    model_ids: list[str] = []
    if len(sys.argv) == 1:
        try:
            start = time.perf_counter()
            models = client.models.list()
            model_ids = sorted(model.id for model in models.data)
            print(f"models_available={len(model_ids)} list_seconds={time.perf_counter() - start:.2f}")
            for model_id in model_ids:
                print(f"  {model_id}")
        except Exception as error:
            print(f"models.list failed ({type(error).__name__}: {error}); continuing with preferred model")

    if len(sys.argv) > 1:
        model = sys.argv[1]
    else:
        model = next((m for m in PREFERRED_MODELS if m in model_ids), PREFERRED_MODELS[0])
    print(f"using_model={model}")

    for label, prompt in PROMPTS:
        start = time.perf_counter()
        try:
            completion = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=200,
                temperature=0.1,
            )
            elapsed = time.perf_counter() - start
            print(f"[{label}] {elapsed:.2f}s -> {(completion.choices[0].message.content or '').strip()}")
        except Exception as error:
            elapsed = time.perf_counter() - start
            print(f"[{label}] {elapsed:.2f}s FAILED {type(error).__name__}: {error}")


if __name__ == "__main__":
    main()