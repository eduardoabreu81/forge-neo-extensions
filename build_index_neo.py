# Builds a Forge Neo extension index from the A1111 index:
# - validates every repo via `gh api` (dead repos are dropped)
# - flags GitHub-archived repos with an "archived" tag
# - adds the curated Forge Neo ecosystem extensions tagged "forge-neo"
# Usage: python build_index_neo.py   (needs gh CLI logged in; caches validation in *.tsv)
import json
import re
import subprocess
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
BASE_INDEX = "https://raw.githubusercontent.com/AUTOMATIC1111/stable-diffusion-webui-extensions/master/index.json"
TODAY = "2026-10-13"

# existing index entries that run on Forge Neo (verified in discussion #1128)
NEO_COMPATIBLE_EXISTING = {
    "cheald/sd-webui-loractl",
    "hako-mikan/sd-webui-lora-block-weight",
    "hako-mikan/sd-webui-negpip",
    "hako-mikan/sd-webui-regional-prompter",
    "muerrilla/sd-webui-detail-daemon",
    "gutris1/sd-hub",
    "SignalFlagZ/sd-webui-civbrowser",
    "Haoming02/sd-webui-prompt-format",
    "Haoming02/sd-webui-vectorscope-cc",
    "Amadeus-AI/img2img-hires-fix",
    "bluelovers/sd-webui-pnginfo-beautify",
    "Extraltodeus/test_my_prompt",
    "hako-mikan/sd-webui-supermerger",
    "Coyote-A/ultimate-upscale-for-automatic1111",
}

# extensions verified on reForge (Panchovix, Gradio 6) as well: they get the reforge tag next to forge-neo
REFORGE_COMPATIBLE = {
    "eduardoabreu81/sd-civitai-browser-neo",
    "eduardoabreu81/sd-pose-3d-neo",
    "eduardoabreu81/sd-regional-boxes-neo",
    "eduardoabreu81/sd-resolution-plus-neo",
    "eduardoabreu81/extra-networks-adv-neo",
    "eduardoabreu81/sd-webui-prompt-studio-neo",
    "eduardoabreu81/sd-webui-tagcomplete-neo",
    "eduardoabreu81/sd-prompt-highlight",
    "eduardoabreu81/sd-webui-prompt-all-in-one-neo",
    "eduardoabreu81/sd-module-folders-neo",
    "eduardoabreu81/anima-reference-forge-neo",
    "eduardoabreu81/krea2-edit-forge-neo",
    "eduardoabreu81/qwen2.1-forge-neo",
    "eduardoabreu81/flux3-image-forge-neo",
    "eduardoabreu81/fibo2-forge-neo",
    "eduardoabreu81/sd-character-finder",
    "eduardoabreu81/sd-cloud-api",
    "eduardoabreu81/sd-wildcard-composer-neo",
    "eduardoabreu81/forge-neo-theme",
    "eduardoabreu81/sd-webui-state-manager-neo",
    "eduardoabreu81/visage-forge-neo",
    "eduardoabreu81/moss-image-forge-neo",
    "eduardoabreu81/ming-image-forge-neo",
    "eduardoabreu81/pan2-forge-neo",
    "eduardoabreu81/magi2-forge-neo",
    "eduardoabreu81/sensenova-forge-neo",
    "eduardoabreu81/ideogram-forge-neo",
    "eduardoabreu81/minimax-h3-forge-neo",
    "eduardoabreu81/iris-z-forge-neo",
    "eduardoabreu81/iris-3b-forge-neo",
    "eduardoabreu81/pjit-21k-forge-neo",
    "eduardoabreu81/idol-forge-neo",
    "eduardoabreu81/sd-webui-merge-studio",
}

# repo -> (display name, category tags) — description comes from GitHub when usable
NEO_ADDITIONS = {
    "eduardoabreu81/iris-3b-forge-neo": ("Iris-3B for Forge Neo", ["models"]),
    "eduardoabreu81/minimax-h3-forge-neo": ("MiniMax H3 for Forge Neo", ["models"]),
    "eduardoabreu81/qwen2.1-forge-neo": ("Qwen-Image 2.1 for Forge Neo", ["models"]),
    "Haoming02/ADetailer-Neo": ("ADetailer-Neo", ["editing"]),
    "abzaloff/aadetailer-neoforge": ("ADetailer NeoForge", ["editing"]),
    "xXIlRizzoXx/adetailer-ultimate": ("ADetailer Ultimate", ["editing"]),
    "Anzhc/aadetailer-reforge": ("ADetailer Reforge", ["editing"]),
    "abzaloff/forge-neo-lama-cleaner": ("Lama Cleaner Neo", ["editing"]),
    "kainatquaderee/sd-webui-reactor-Nsfw_freedom": ("ReActor NSFW Freedom", ["editing"]),
    "ototadana/sd-face-editor": ("Face Editor", ["editing"]),
    "eduardoabreu81/sd-webui-prompt-all-in-one-neo": ("Prompt All In One NEO", ["prompting", "tab"]),
    "eduardoabreu81/sd-webui-tagcomplete-neo": ("TagComplete Neo", ["prompting"]),
    "eduardoabreu81/sd-webui-prompt-studio-neo": ("Prompt Studio Neo", ["prompting"]),
    "eduardoabreu81/sd-prompt-highlight": ("Prompt Highlight", ["prompting"]),
    "abzaloff/sd-dynamic-prompts": ("Dynamic Prompts Neo", ["prompting"]),
    "zeydsama/sd-forge-prompt-save": ("Prompt Save (Forge)", ["prompting"]),
    "Haoming02/sd-webui-yapping": ("Yapping", ["prompting"]),
    "eduardoabreu81/sd-wildcard-composer-neo": ("Wildcard Composer Neo", ["prompting"]),
    "abzaloff/composer_forge_neo": ("Composer Forge Neo", ["prompting"]),
    "abzaloff/sd-webui-lora-quickpick": ("LoRA Quickpick", ["script"]),
    "kiygskr/sd-webui-lora-block-weight-forgeneo-anima": ("LoRA Block Weight (ForgeNeo Anima)", ["script"]),
    "hako-mikan/sd-webui-traintrain": ("TrainTrain", ["training"]),
    "eduardoabreu81/sd-webui-merge-studio": ("Merge Studio", ["tab", "script"]),
    "kiygskr/sd-webui-supermerger-forgeneo-anima": ("SuperMerger (ForgeNeo Anima)", ["script", "tab"]),
    "aiai-r/sd-webui-supermerger-forgeneo-anima": ("SuperMerger ForgeNeo Anima (aiai-r)", ["script", "tab"]),
    "darkninjavn/sd-webui-runtime-merger-neo-Anima": ("Runtime Merger Neo Anima", ["script", "tab"]),
    "eduardoabreu81/sd-civitai-browser-neo": ("Civitai Browser Neo", ["tab", "models", "online"]),
    "masterofobzene/sd-civitai-browser-plus-NEO": ("Civitai Browser Plus NEO", ["tab", "models", "online"]),
    "Squibeel/models-info": ("Models Info (Neo)", ["models"]),
    "Metachs/sdwebui-nai-api": ("NAI API", ["models", "online"]),
    "cataclisma/sd-webui-agent-scheduler-neo": ("Agent Scheduler Neo", ["tab"]),
    "seti9585/sd-webui-tde-sampler": ("TDE Sampler", ["script"]),
    "seti9585/sd-webui-rk-sampler": ("RK Sampler", ["script"]),
    "zeydsama/sd-forge-res4lyf": ("RES4LYF (Forge)", ["script"]),
    "zeydsama/sd-forge-beta57": ("Beta57", ["script"]),
    "zeydsama/sd-forge-dlss5": ("DLSS5", ["script"]),
    "aoleg/Neo_ExtraSchedulers": ("Extra Schedulers (Neo)", ["script"]),
    "Haoming02/sd-forge-couple": ("Attention Couple", ["prompting"]),
    "Haoming02/sd-forge-ic-light": ("IC-Light", ["editing"]),
    "aoleg/neo-krea2-negpip": ("NegPiP (Krea 2)", ["prompting"]),
    "aoleg/neo-krea2-conditioning": ("Krea 2 Conditioning Control", ["prompting"]),
    "aoleg/Neo-Krea2-NAG": ("Krea2 NAG", ["prompting"]),
    "eduardoabreu81/krea2-edit-forge-neo": ("Krea 2 Edit V2", ["editing"]),
    "aoleg/ComfyUI-SPEED": ("SPEED", ["script"]),
    "aoleg/ComfyUI-Colorcraft": ("Colorcraft", ["editing", "manipulations"]),
    "aoleg/seedvr2-webui-neo-extension": ("SeedVR2 (Neo)", ["manipulations"]),
    "eduardoabreu81/sd-webui-state-manager-neo": ("State Manager Neo", ["UI related", "script"]),
    "BulbulLeung/forge-split-extra-networks": ("Split Extra Networks", ["UI related"]),
    "BulbulLeung/sd-generation-layout": ("Generation Layout", ["UI related"]),
    "diamfang/sd-webui-folder-switcher": ("Folder Switcher", ["UI related"]),
    "diamfang/sd-webui-smooth-progress": ("Smooth Progress", ["UI related"]),
    "masterofobzene/preset-manager-neo": ("Preset Manager Neo", ["script", "UI related"]),
    "seti9585/sd-webui-TIPO-PNGInfo-Restore": ("TIPO PNGInfo Restore", ["script"]),
    "hirorohi03/repeat-generate-4NEO": ("Repeat Generate 4NEO", ["script"]),
    "hirorohi03/stable-diffusion-webui-wd14-tagger": ("WD 1.4 Tagger (Neo)", ["script", "query"]),
    "sdprompts/xCloneCleaner": ("xCloneCleaner", ["models"]),
    "eduardoabreu81/moss-image-forge-neo": ("MOSS-Image for Forge Neo", ["models"]),
    "eduardoabreu81/fibo2-forge-neo": ("FIBO 2 for Forge Neo", ["models"]),
    "eduardoabreu81/sd-regional-boxes-neo": ("Regional Boxes", ["prompting"]),
    "flyfront/sd-forge-negpip": ("NegPiP (Krea 2 / MOSS-Image)", ["prompting"]),
    "sca-285/sd-steer-cfg-attention-guidance": ("Steer CFG Attention Guidance", ["script"]),
    "eduardoabreu81/visage-forge-neo": ("Visage", ["editing"]),
    "sca-285/sd-Impact-ADetailer-Neo": ("Impact ADetailer Neo", ["editing"]),
    "abzaloff/sd-webui-reactor": ("ReActor (abzaloff)", ["editing"]),
    "sca-285/sd-webui-prompt-vault": ("Prompt Vault", ["prompting"]),
    "sca-285/sd-forge-neo-LORA-mixer": ("LoRA Mixer", ["script"]),
    "sca-285/sd-kitchen-samplers": ("Kitchen Samplers", ["script"]),
    "sca-285/sd-forge-auto-color-corrector": ("Auto Color Corrector", ["editing"]),
    "sca-285/sd-forge-optical-realism": ("Optical Realism", ["editing"]),
    "sca-285/sd-webui-digital-mastering": ("Digital Mastering", ["editing"]),
    "sca-285/sd-webui-photopea-embed-ReForge-Neo": ("Photopea Embed (ReForge / Neo)", ["tab", "editing"]),
    "sca-285/sd-webui-lobe-theme-redux": ("Lobe Theme Redux", ["UI related"]),
    "sca-285/sd-forge-notebook": ("Forge Notebook", ["UI related"]),
    "AMGarkin/sd-webui-florence-2-neo": ("Florence-2 (Neo)", ["query"]),
    "eduardoabreu81/anima-reference-forge-neo": ("Anima Reference", ["editing"]),
    "eduardoabreu81/idol-forge-neo": ("Idol for Forge Neo", ["models"]),
    "ukr8b3g-cmyk/Prompt-Effect-Forge-Neo": ("Prompt Effect Forge Neo", ["prompting", "tab"]),
    "eduardoabreu81/sd-model-profiles-neo": ("Model Profiles", ["UI related", "script"]),
    "eduardoabreu81/sd-resolution-plus-neo": ("Resolution Plus", ["UI related"]),
    "eduardoabreu81/sd-cloud-api": ("Cloud API", ["models", "online"]),
    "abzaloff/forge-neo-krea2-enhancer": ("Krea2 Enhancer", ["prompting"]),
    "abzaloff/sd-forge-sve": ("Seed Variance Enhancer", ["script"]),
    "abzaloff/mistral_prompt_extension": ("Mistral Prompt", ["prompting", "query", "online"]),
    "abzaloff/forge-neo-aspect-ratio-helper": ("Aspect Ratio Helper (Neo)", ["UI related"]),
    "abzaloff/forge-neo-converter": ("Forge Neo Converter", ["models"]),
    "abzaloff/small-translate": ("Small Translate", ["prompting", "online"]),
    "abzaloff/forge-neo-colorizer": ("Forge Neo Colorizer", ["editing", "manipulations"]),
    "abzaloff/tagger_prompt": ("Tagger Prompt", ["prompting", "query"]),
    "abzaloff/forge-neo-vram-ram-cleaner": ("VRAM/RAM Cleaner", ["UI related", "script"]),
    "abzaloff/forge-inpaint-support": ("Inpaint Support", ["editing", "UI related"]),
    "ukr8b3g-cmyk/Forge-System-Monitor": ("Forge System Monitor", ["UI related"]),
    "txt2bear/master-presets-forge-neo": ("Master Presets", ["UI related"]),
    "ukr8b3g-cmyk/Speech-Bubble-Comic-Editor-for-Forge-Neo": ("Speech Bubble Comic Editor", ["UI related", "editing"]),
    "ukr8b3g-cmyk/sd-webui-forge-neo-auto-vram-purge": ("Forge Neo Auto VRAM Purge", ["UI related", "script"]),
    "ukr8b3g-cmyk/TagComplete-Neo-Multi-CSV": ("TagComplete Neo Multi-CSV", ["prompting"]),
    "ukr8b3g-cmyk/Forge-Neo-Resolution-Presets": ("Forge Neo Resolution Presets", ["UI related"]),
    "ukr8b3g-cmyk/Style-Order-Manager": ("Style Order Manager", ["UI related"]),
    "ukr8b3g-cmyk/Background-Prompter": ("Background Prompter", ["prompting"]),
    "AMGarkin/sd-webui-prompt-refiner": ("Prompt Refiner", ["prompting", "tab"]),
    "bluelovers/sd-webui-agent-scheduler": ("Agent Scheduler (bluelovers)", ["tab"]),
    "bluelovers/Config-Presets": ("Config Presets (bluelovers)", ["UI related"]),
    "eduardoabreu81/iris-z-forge-neo": ("Iris-Z for Forge Neo", ["models"]),
    "eduardoabreu81/iris-360-forge": ("Iris 360 for Forge", ["models"]),
    "eduardoabreu81/flux3-image-forge-neo": ("FLUX 3 Image for Forge Neo", ["models"]),
    "eduardoabreu81/ltx-video-forge-neo": ("LTX Video for Forge Neo", ["models"]),
    "eduardoabreu81/pan2-forge-neo": ("PAN 2 for Forge Neo", ["models"]),
    "eduardoabreu81/magi2-forge-neo": ("MAGI-2 for Forge Neo", ["models"]),
    "eduardoabreu81/pjit-21k-forge-neo": ("P-JiT 21K for Forge Neo", ["models"]),
    "eduardoabreu81/forge-neo-int4-w4a8": ("INT4 W4A8 for Forge Neo", ["models", "script"]),
    "eduardoabreu81/forge-neo-turing-fp16": ("Turing FP16 for Forge Neo", ["models", "script"]),
    "eduardoabreu81/forge-neo-theme": ("Forge Neo Theme", ["UI related"]),
    "AMGarkin/sd-webui-forge-neo-model-converter": ("Forge Neo Model Converter", ["models"]),
    "eduardoabreu81/sd-module-folders-neo": ("Module Folders", ["UI related"]),
    "Guyanonymous-x/guyanonymous_prompt_studio_sdwebui_extension": ("Guyanonymous' Prompt Studio", ["prompting", "tab"]),
    "Guyanonymous-x/Guyanonymous-Forge-Neo-Image-to-Prompt": ("Image to Prompt", ["tab", "prompting", "query"]),
    "Guyanonymous-x/Guyanonymous-sd-webui-and-Forge-Neo-Metadata-Prompt-Comment-Inserter": ("Prompt Comment Inserter", ["script", "prompting"]),
    "Guyanonymous-x/Guyanonymous_sd_webui_PromptPreview": ("Prompt Under Preview", ["UI related"]),
    "ukr8b3g-cmyk/Forge-Neo-Image-Tagger": ("Forge Neo Image Tagger", ["tab", "prompting", "query"]),
    "ukr8b3g-cmyk/Forge-Neo-Civitai-Model-Info": ("Civitai Model Info", ["tab", "models", "online"]),
    "CjBloodZ/sd-forge-kandinsky-sr": ("Kandinsky SR", ["manipulations", "extras"]),
    "CjBloodZ/sd-webui-aspect-ratio-size-n-side": ("Size-n-Side", ["UI related"]),
    "CjBloodZ/sd-webui-creative-prompt-enhancer": ("Creative Prompt Enhancer", ["prompting"]),
    "eduardoabreu81/sd-pose-3d-neo": ("Pose 3D", ["manipulations"]),
    "eduardoabreu81/sd-forge-controlnet-plus": ("ControlNet Plus", ["manipulations"]),
    "eduardoabreu81/sd-forge-music-neo": ("Music for Forge Neo", ["models", "tab"]),
    "eduardoabreu81/ming-image-forge-neo": ("Ming-Image for Forge Neo", ["models"]),
    "eduardoabreu81/sensenova-forge-neo": ("SenseNova-U1.6 for Forge Neo", ["models"]),
    "Eyn-C/sd-forge-llama-killer": ("Llama Killer", ["script"]),
    "eduardoabreu81/sd-character-finder": ("Character Finder", ["prompting", "tab"]),
    "eduardoabreu81/ideogram-forge-neo": ("Ideogram for Forge Neo", ["models"]),
    "eduardoabreu81/extra-networks-adv-neo": ("Extra Networks Advanced", ["UI related"]),
    "ukr8b3g-cmyk/Quicksettings-Layout": ("Quicksettings Layout", ["UI related"]),
    "ukr8b3g-cmyk/easy-prompt-selector-edit": ("Easy Prompt Selector Edit", ["prompting"]),
    "aoleg/sd-webui-agent-scheduler-neo": ("Agent Scheduler (aoleg)", ["tab"]),
    "Guyanonymous-x/guyanonymous_prompts_between_lines_sdwebui_extension": ("Prompts Between Lines", ["script", "prompting"]),
    "Guyanonymous-x/guyanonymous_drop_and_create_sdwebui_extension": ("Guyanonymous' Drop and Create", ["tab", "prompting"]),
    "eduardoabreu81/sd-samplers-plus": ("Samplers Plus", ["script"]),
    "NeverStopGivingUp/forge-wheel-presets": ("Forge Wheel Presets", ["UI related"]),
    "no-yoshimatsu/sd-webui-active-tab-highlight": ("Active Tab Highlight", ["UI related"]),
    "no-yoshimatsu/sd-webui-prompt-toolbar-layout-fix": ("Prompt Toolbar Layout Fix", ["UI related"]),
    "no-yoshimatsu/sd-webui-prompt-color-picker-scroll-fix": ("Prompt Color Picker Scroll Fix", ["UI related"]),
    "LeonWGal/anima-ref-adapter-neo": ("Anima Ref Adapter", ["editing"]),
    "dsw1357/forge-neo-bsk-anima-camera-control": ("BSK Anima Camera Control", ["prompting"]),
    "pflky/sd-webui-nebula-theme": ("Nebula Theme", ["UI related"]),
    "mirabarukaso/forge-kandinsky-imagesr-fp16": ("Kandinsky ImageSR FP16", ["manipulations"]),
    "mirabarukaso/forge-turing-fp16": ("Forge Turing FP16 (mirabarukaso)", ["models", "script"]),
    "masterofobzene/sd-forge-neo-notification-sound": ("Notification Sound", ["UI related"]),
    "AMGarkin/sd-web-ui-forge-neo-memory": ("Forge Neo Memory", ["models"]),
    "a-l-e-x-d-s-9/forge-neo-toolkit": ("Forge Neo Toolkit", ["script", "UI related"]),
    "a-l-e-x-d-s-9/forge-metadata-replay": ("Metadata Replay", ["script", "prompting"]),
    "a-l-e-x-d-s-9/forge-layout-editor": ("Forge Layout Editor", ["tab", "prompting"]),
    "a-l-e-x-d-s-9/sd-webui-agent-scheduler-neo": ("Agent Scheduler Neo (alexds9)", ["tab"]),
    "ukr8b3g-cmyk/sd-forge-neo-dave": ("DAVE for Forge Neo", ["script"]),
    "CoolWind-NightRain/sd-webui-preset-model-matcher": ("Preset Model Matcher", ["UI related"]),
    "CoolWind-NightRain/sd-webui-prompt-studio-local-deployment": ("Prompt Studio Local Deployment", ["prompting", "tab"]),
    "AMGarkin/sd-forge-neo-imagesr": ("Kandinsky ImageSR and SeedVR2", ["manipulations", "extras"]),
    "Guyanonymous-x/guyanonymous_exact_filename_sdwebui_extension": ("Exact Filename", ["script", "prompting"]),
    "Merueru/forge-prompt-sets": ("Forge Prompt Sets", ["prompting", "UI related"]),
    "Merueru/forge-simple-queue": ("Forge Simple Queue", ["UI related"]),
    "Merueru/forge-better-cards": ("Forge Better Cards", ["UI related"]),
    "Merueru/forge-model-compat-badges": ("Forge Model Compat Badges", ["UI related"]),
    "Merueru/forge-card-favorites": ("Forge Card Favorites", ["UI related"]),
    "Merueru/forge-nsfw-card-blur": ("Forge NSFW Card Blur", ["UI related"]),
    "Merueru/forge-random-card-sort": ("Forge Random Card Sort", ["UI related"]),
    "ValentynTulub/forge-neo-afterburner": ("Forge Neo Afterburner", ["script", "UI related"]),
    "ValentynTulub/sd-webui-fogre-neo-memory-release": ("Memory Release", ["UI related", "tab", "script"]),
}


NEO_DESCRIPTION_OVERRIDES = {
    "ValentynTulub/forge-neo-afterburner": (
        "Lowers the GPU power or temperature limit, or switches saved MSI Afterburner profiles, during generation on Windows, "
        "and restores it afterwards. Off by default, and MSI Afterburner has to be running."
    ),
    "ValentynTulub/sd-webui-fogre-neo-memory-release": (
        "Unloads models from VRAM on demand without closing Forge Neo. Includes a free VRAM readout and optional cache cleanup after generation."
    ),
    "Eyn-C/sd-forge-llama-killer": (
        "Frees VRAM and system RAM held by Ollama and local llama.cpp servers before Forge Neo generation. "
        "Tries to unload models first, but can stop busy runners or standalone servers."
    ),
    "dsw1357/forge-neo-bsk-anima-camera-control": (
        "Moves a camera around the subject on an orbit, in txt2img on Anima: direction, height, distance and tilt become camera tags and the BSK Anima Camera Control LoRA in the prompt. The LoRA is downloaded separately"
    ),
    "pflky/sd-webui-nebula-theme": (
        "A dark theme with cyan accents, plus LoRA tags as chips under the prompt with strength buttons, brightness controls for the interface and the preview, a minimalist fullscreen viewer and a new PNG Info view"
    ),
    "mirabarukaso/forge-kandinsky-imagesr-fp16": (
        "Kandinsky ImageSR 2.0 upscaler with an fp16 mode for cards without bfloat16, as an img2img script or in place of the Hires. fix second pass, with a REST API. Needs the Diffusers model folder (about 8 GB)"
    ),
    "mirabarukaso/forge-turing-fp16": (
        "Two switches in Settings for Turing cards (RTX 20): run the model in fp16 and cast SageAttention to fp16. An optional installer sets up SageAttention, and Forge must then start with --skip-install"
    ),
    "masterofobzene/sd-forge-neo-notification-sound": (
        "Plays your notification.mp3 when a generation ends, even with the browser minimized. Windows only"
    ),
    "AMGarkin/sd-web-ui-forge-neo-memory": (
        "Lowers peak system RAM so larger models can load: the text encoder, diffusion model and VAE are loaded only when each phase needs them and released after. If even the diffusion model doesn't fit, it can stream layers from disk to a CUDA GPU, at the cost of slower steps. Auto mode, no startup arguments needed"
    ),
}


def gh_repo(repo):
    """repo -> (full_name, archived, pushed, stars, created, branch, description) or None if 404."""
    out = subprocess.run(
        ["gh", "api", f"repos/{repo}", "--jq",
         '[.full_name, (.archived|tostring), (.pushed_at[:10]), (.stargazers_count|tostring), (.created_at[:10]), .default_branch, (.description // "")] | @tsv'],
        capture_output=True, text=True)
    if out.returncode != 0:
        return None
    return out.stdout.rstrip("\n").split("\t")  # rstrip only newline: empty description keeps the trailing tab


def load_cache(path):
    cache = {}
    if Path(path).exists():
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            parts = line.split("\t")
            if len(parts) >= 7:
                cache[parts[0]] = parts
    return cache


def main():
    base = json.loads((HERE / "a1111_index.json").read_text(encoding="utf-8"))
    tags_root = base.get("tags", {})
    tags_root["forge-neo"] = "Made for / verified with Forge Neo (sd-webui-forge-classic)"
    tags_root["reforge"] = "Also runs on reForge (Panchovix, Gradio 6)"

    cache = load_cache(HERE / "idx_status.tsv")
    additions_cache = load_cache(HERE / "neo_status.tsv")

    extensions = []
    dropped, archived, neo_tagged = [], 0, 0

    for ext in base["extensions"]:
        url = ext.get("url", "")
        m = re.search(r"github\.com/([^/\" ]+)", url)
        repo = (ext.get("full_name") or (m.group(1) if m else "")).strip()
        if not m and "github.com" not in url:
            extensions.append(ext)  # non-GitHub host (e.g. the Gitea one) — keep as is
            continue
        info = cache.get(repo) or ([None] + gh_repo(repo))
        if not info or info[1] in (None, "DEAD"):
            dropped.append(repo)
            continue
        if info[2] == "true":
            dropped.append(f"{repo} (archived)")
            continue
        full, arch, pushed, stars, created, branch, gh_desc = info[1:8]
        entry = dict(ext)
        entry["full_name"] = full
        entry["url"] = f"https://github.com/{full}"
        entry["github_description"] = gh_desc
        entry["stars"] = int(stars)
        entry["created_at"] = f"{created}T00:00:00Z"
        entry["commit_time"] = f"{pushed}T00:00:00Z"
        entry["default_branch"] = branch
        entry_tags = entry.get("tags", [])
        if repo in NEO_COMPATIBLE_EXISTING or full in NEO_COMPATIBLE_EXISTING:
            if "forge-neo" not in entry_tags:
                entry_tags.append("forge-neo")
            neo_tagged += 1
        entry["tags"] = entry_tags
        if "forge-neo" in entry_tags:
            entry["name"] = "\U0001F7E2 " + entry["name"]  # green dot marker, visible in the EXTENSION column
        extensions.append(entry)

    def norm_url(u):
        return re.sub(r"\.git$", "", u.strip().rstrip("/"))

    seen = {norm_url(e["url"]) for e in extensions}
    for repo, (name, cat_tags) in NEO_ADDITIONS.items():
        canonical = f"https://github.com/{repo}"
        if norm_url(canonical) in seen:
            continue  # already in the base index under a .git/renamed URL
        info = additions_cache.get(repo) or ([None] + gh_repo(repo))
        if not info or info[1] in (None, "DEAD"):
            dropped.append(repo)
            continue
        # the additions TSV stores .name in col 1 (no owner) — the key IS the canonical owner/repo
        _, arch, pushed, stars, created, branch, gh_desc = info[1:8]
        full = repo
        desc = NEO_DESCRIPTION_OVERRIDES.get(repo, gh_desc if len(gh_desc) >= 20 else name)
        extensions.append({
            "name": f"\U0001F7E2 {name}",
            "url": canonical,
            "description": desc,
            "added": TODAY,
            "tags": ["forge-neo"] + (["reforge"] if repo in REFORGE_COMPATIBLE else []) + cat_tags,
            "full_name": full,
            "github_description": gh_desc,
            "stars": int(stars),
            "created_at": f"{created}T00:00:00Z",
            "commit_time": f"{pushed}T00:00:00Z",
            "default_branch": branch,
        })
        seen.add(norm_url(canonical))
        neo_tagged += 1

    out = {"tags": tags_root, "extensions": extensions}
    dest = HERE / "index.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"entradas: {len(extensions)} (base {len(base['extensions'])} + {len(NEO_ADDITIONS)} novas)")
    print(f"removidas ({len(dropped)}): " + ", ".join(dropped))
    print(f"com tag forge-neo: {neo_tagged}")
    print(f"salvo em: {dest}")


if __name__ == "__main__":
    main()
