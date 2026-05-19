"""
Chatterbox unified dashboard — TTS, Turbo TTS, Voice Conversion, Multilingual TTS.
Run: python dashboard.py
"""

import random
import numpy as np
import torch
import gradio as gr

DEVICE = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"

EVENT_TAGS = [
    "[clear throat]", "[sigh]", "[shush]", "[cough]", "[groan]",
    "[sniff]", "[gasp]", "[chuckle]", "[laugh]",
]

LANGUAGES = {
    "English": "en", "French": "fr", "Spanish": "es", "German": "de",
    "Italian": "it", "Portuguese": "pt", "Dutch": "nl", "Polish": "pl",
    "Russian": "ru", "Chinese": "zh", "Japanese": "ja", "Korean": "ko",
}

CSS = """
.dashboard-header {
    background: linear-gradient(135deg, #1e1b4b 0%, #312e81 50%, #4338ca 100%);
    border-radius: 12px;
    padding: 24px 32px;
    margin-bottom: 8px;
}
.dashboard-header h1 { color: #fff !important; margin: 0 !important; font-size: 2rem !important; }
.dashboard-header p  { color: #c7d2fe !important; margin: 4px 0 0 !important; }
.device-badge {
    display: inline-block;
    background: #4f46e5;
    color: #fff;
    border-radius: 20px;
    padding: 2px 14px;
    font-size: 13px;
    font-weight: 600;
    margin-top: 8px;
}
.tag-row {
    display: flex !important;
    flex-wrap: wrap !important;
    gap: 6px !important;
    border: none !important;
    background: transparent !important;
}
.tag-btn {
    min-width: fit-content !important;
    width: auto !important;
    height: 30px !important;
    font-size: 12px !important;
    background: #eef2ff !important;
    border: 1px solid #c7d2fe !important;
    color: #3730a3 !important;
    border-radius: 6px !important;
    padding: 0 10px !important;
    margin: 0 !important;
    box-shadow: none !important;
}
.tag-btn:hover { background: #c7d2fe !important; }
.generate-btn { background: #4f46e5 !important; }
footer { display: none !important; }
"""

INSERT_TAG_JS = """
(tag_val, current_text) => {
    const textarea = document.querySelector('.turbo-textbox textarea');
    if (!textarea) return current_text + " " + tag_val;
    const start = textarea.selectionStart, end = textarea.selectionEnd;
    const pre  = (start > 0 && current_text[start-1] !== ' ') ? ' ' : '';
    const post = (end < current_text.length && current_text[end] !== ' ') ? ' ' : '';
    return current_text.slice(0, start) + pre + tag_val + post + current_text.slice(end);
}
"""


def set_seed(seed: int):
    if seed != 0:
        torch.manual_seed(seed)
        np.random.seed(seed)
        random.seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)


# ── Model loaders (lazy, cached in gr.State) ──────────────────────────────────

def load_tts(state):
    if state is not None:
        return state, gr.update(value="✓ Model loaded", interactive=False)
    from chatterbox.tts import ChatterboxTTS
    model = ChatterboxTTS.from_pretrained(DEVICE)
    return model, gr.update(value="✓ Model loaded", interactive=False)


def load_turbo(state):
    if state is not None:
        return state, gr.update(value="✓ Turbo loaded", interactive=False)
    from chatterbox.tts_turbo import ChatterboxTurboTTS
    model = ChatterboxTurboTTS.from_pretrained(DEVICE)
    return model, gr.update(value="✓ Turbo loaded", interactive=False)


def load_vc(state):
    if state is not None:
        return state, gr.update(value="✓ VC loaded", interactive=False)
    from chatterbox.vc import ChatterboxVC
    model = ChatterboxVC.from_pretrained(DEVICE)
    return model, gr.update(value="✓ VC loaded", interactive=False)


def load_multilingual(state):
    if state is not None:
        return state, gr.update(value="✓ Multilingual loaded", interactive=False)
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    model = ChatterboxMultilingualTTS.from_pretrained(DEVICE)
    return model, gr.update(value="✓ Multilingual loaded", interactive=False)


# ── Generation functions ──────────────────────────────────────────────────────

def generate_tts(model, text, ref_audio, exaggeration, cfg_weight, temperature,
                 seed, min_p, top_p, repetition_penalty):
    if model is None:
        raise gr.Error("Click 'Load Model' first.")
    set_seed(seed)
    wav = model.generate(
        text,
        audio_prompt_path=ref_audio or None,
        exaggeration=exaggeration,
        temperature=temperature,
        cfg_weight=cfg_weight,
        min_p=min_p,
        top_p=top_p,
        repetition_penalty=repetition_penalty,
    )
    return model.sr, wav.squeeze(0).numpy()


def generate_turbo(model, text, ref_audio, temperature, seed,
                   min_p, top_p, top_k, repetition_penalty, norm_loudness):
    if model is None:
        raise gr.Error("Click 'Load Turbo' first.")
    set_seed(seed)
    wav = model.generate(
        text,
        audio_prompt_path=ref_audio or None,
        temperature=temperature,
        min_p=min_p,
        top_p=top_p,
        top_k=int(top_k),
        repetition_penalty=repetition_penalty,
        norm_loudness=norm_loudness,
    )
    return model.sr, wav.squeeze(0).numpy()


def generate_vc(model, source_audio, target_voice):
    if model is None:
        raise gr.Error("Click 'Load VC Model' first.")
    if source_audio is None:
        raise gr.Error("Upload a source audio file.")
    wav = model.generate(source_audio, target_voice_path=target_voice or None)
    return model.sr, wav.squeeze(0).numpy()


def generate_multilingual(model, text, language_name, ref_audio):
    if model is None:
        raise gr.Error("Click 'Load Multilingual' first.")
    lang_id = LANGUAGES.get(language_name, "en")
    wav = model.generate(
        text,
        language_id=lang_id,
        audio_prompt_path=ref_audio or None,
    )
    return model.sr, wav.squeeze(0).numpy()


# ── UI ────────────────────────────────────────────────────────────────────────

with gr.Blocks(title="Chatterbox Dashboard", css=CSS, theme=gr.themes.Soft()) as demo:

    gr.HTML(f"""
    <div class="dashboard-header">
        <h1>🎙 Chatterbox Dashboard</h1>
        <p>Text-to-Speech · Voice Cloning · Voice Conversion · Multilingual</p>
        <span class="device-badge">Device: {DEVICE.upper()}</span>
    </div>
    """)

    with gr.Tabs():

        # ── Tab 1: Standard TTS ───────────────────────────────────────────────
        with gr.Tab("🗣 TTS / Voice Clone"):
            tts_state = gr.State(None)
            with gr.Row():
                with gr.Column(scale=3):
                    tts_text = gr.Textbox(
                        label="Text to synthesise",
                        placeholder="Enter up to ~300 characters…",
                        lines=4,
                        value="Now let's make my mum's favourite — three mars bars into the pan, add the tuna, stir for a bit. A sprinkle of olive oil and some tomato ketchup. Oh boy, this is going to be incredible.",
                    )
                    tts_ref = gr.Audio(
                        sources=["upload", "microphone"],
                        type="filepath",
                        label="Reference voice (optional — leave blank for default voice)",
                    )
                    with gr.Row():
                        tts_exaggeration = gr.Slider(0.25, 2.0, value=0.5, step=0.05,
                                                     label="Exaggeration (0.5 = neutral)")
                        tts_cfg = gr.Slider(0.0, 1.0, value=0.5, step=0.05,
                                            label="CFG / Pace")
                    with gr.Accordion("Advanced", open=False):
                        tts_seed = gr.Number(value=0, label="Seed (0 = random)")
                        tts_temp = gr.Slider(0.05, 5.0, value=0.8, step=0.05, label="Temperature")
                        tts_minp = gr.Slider(0.0, 1.0, value=0.05, step=0.01, label="Min-P")
                        tts_topp = gr.Slider(0.0, 1.0, value=1.0, step=0.01, label="Top-P")
                        tts_rep  = gr.Slider(1.0, 2.0, value=1.2, step=0.1,  label="Repetition penalty")
                    with gr.Row():
                        tts_load_btn = gr.Button("Load Model", variant="secondary")
                        tts_run_btn  = gr.Button("Generate 🎙", variant="primary", elem_classes=["generate-btn"])
                with gr.Column(scale=2):
                    tts_output = gr.Audio(label="Output")

            tts_load_btn.click(load_tts, [tts_state], [tts_state, tts_load_btn])
            tts_run_btn.click(
                generate_tts,
                [tts_state, tts_text, tts_ref, tts_exaggeration, tts_cfg,
                 tts_temp, tts_seed, tts_minp, tts_topp, tts_rep],
                tts_output,
            )

        # ── Tab 2: Turbo TTS ──────────────────────────────────────────────────
        with gr.Tab("⚡ Turbo TTS"):
            turbo_state = gr.State(None)
            with gr.Row():
                with gr.Column(scale=3):
                    turbo_text = gr.Textbox(
                        label="Text to synthesise",
                        placeholder="Use [chuckle], [sigh] etc. to add expression…",
                        lines=4,
                        elem_classes=["turbo-textbox"],
                        value="Oh, that's hilarious! [chuckle] Um anyway, we do have a new model in store — it's the SkyNet T-800 series and it's got basically everything, including AI integration. Would you like me to get some prices for you?",
                    )
                    gr.Markdown("**Insert paralinguistic tag at cursor:**")
                    with gr.Row(elem_classes=["tag-row"]):
                        for tag in EVENT_TAGS:
                            btn = gr.Button(tag, elem_classes=["tag-btn"])
                            btn.click(None, [btn, turbo_text], turbo_text, js=INSERT_TAG_JS)

                    turbo_ref = gr.Audio(
                        sources=["upload", "microphone"],
                        type="filepath",
                        label="Reference voice (optional)",
                    )
                    with gr.Accordion("Advanced", open=False):
                        turbo_seed  = gr.Number(value=0, label="Seed (0 = random)")
                        turbo_temp  = gr.Slider(0.05, 2.0, value=0.8,  step=0.05, label="Temperature")
                        turbo_topp  = gr.Slider(0.0,  1.0,  value=0.95, step=0.01, label="Top-P")
                        turbo_topk  = gr.Slider(0,    1000, value=1000, step=10,   label="Top-K")
                        turbo_rep   = gr.Slider(1.0,  2.0,  value=1.2,  step=0.05, label="Repetition penalty")
                        turbo_minp  = gr.Slider(0.0,  1.0,  value=0.0,  step=0.01, label="Min-P")
                        turbo_norm  = gr.Checkbox(value=True, label="Normalise loudness (−27 LUFS)")
                    with gr.Row():
                        turbo_load_btn = gr.Button("Load Turbo", variant="secondary")
                        turbo_run_btn  = gr.Button("Generate ⚡", variant="primary", elem_classes=["generate-btn"])
                with gr.Column(scale=2):
                    turbo_output = gr.Audio(label="Output")

            turbo_load_btn.click(load_turbo, [turbo_state], [turbo_state, turbo_load_btn])
            turbo_run_btn.click(
                generate_turbo,
                [turbo_state, turbo_text, turbo_ref, turbo_temp, turbo_seed,
                 turbo_minp, turbo_topp, turbo_topk, turbo_rep, turbo_norm],
                turbo_output,
            )

        # ── Tab 3: Voice Conversion ───────────────────────────────────────────
        with gr.Tab("🔄 Voice Conversion"):
            vc_state = gr.State(None)
            with gr.Row():
                with gr.Column(scale=3):
                    gr.Markdown(
                        "Convert any audio to sound like a target voice. "
                        "Upload the audio you want to convert and a reference clip of the target voice."
                    )
                    vc_source = gr.Audio(
                        sources=["upload", "microphone"],
                        type="filepath",
                        label="Source audio (what to convert)",
                    )
                    vc_target = gr.Audio(
                        sources=["upload", "microphone"],
                        type="filepath",
                        label="Target voice reference",
                    )
                    with gr.Row():
                        vc_load_btn = gr.Button("Load VC Model", variant="secondary")
                        vc_run_btn  = gr.Button("Convert 🔄", variant="primary", elem_classes=["generate-btn"])
                with gr.Column(scale=2):
                    vc_output = gr.Audio(label="Converted audio")

            vc_load_btn.click(load_vc, [vc_state], [vc_state, vc_load_btn])
            vc_run_btn.click(generate_vc, [vc_state, vc_source, vc_target], vc_output)

        # ── Tab 4: Multilingual TTS ───────────────────────────────────────────
        with gr.Tab("🌍 Multilingual"):
            ml_state = gr.State(None)
            with gr.Row():
                with gr.Column(scale=3):
                    ml_text = gr.Textbox(
                        label="Text to synthesise",
                        lines=4,
                        placeholder="Enter text in your chosen language…",
                        value="Bonjour, comment ça va? Ceci est le modèle de synthèse vocale multilingue Chatterbox.",
                    )
                    ml_language = gr.Dropdown(
                        choices=list(LANGUAGES.keys()),
                        value="French",
                        label="Language",
                    )
                    ml_ref = gr.Audio(
                        sources=["upload", "microphone"],
                        type="filepath",
                        label="Reference voice (optional)",
                    )
                    with gr.Row():
                        ml_load_btn = gr.Button("Load Multilingual", variant="secondary")
                        ml_run_btn  = gr.Button("Generate 🌍", variant="primary", elem_classes=["generate-btn"])
                with gr.Column(scale=2):
                    ml_output = gr.Audio(label="Output")

            ml_load_btn.click(load_multilingual, [ml_state], [ml_state, ml_load_btn])
            ml_run_btn.click(generate_multilingual, [ml_state, ml_text, ml_language, ml_ref], ml_output)

    gr.HTML("""
    <div style="text-align:center; color:#6b7280; font-size:12px; margin-top:16px;">
        Powered by <strong>Chatterbox TTS</strong> by Resemble AI
    </div>
    """)

if __name__ == "__main__":
    demo.queue(max_size=10, default_concurrency_limit=1).launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
        show_error=True,
    )
