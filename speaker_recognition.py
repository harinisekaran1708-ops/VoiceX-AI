
import os
import json
import io
import numpy as np
import soundfile as sf
import torch




# --------------------------------
# FOLDER TO STORE SPEAKER DATA
# --------------------------------

DATA_FOLDER = "data"
SPEAKER_FILE = os.path.join(DATA_FOLDER, "speakers.json")

os.makedirs(DATA_FOLDER, exist_ok=True)


# --------------------------------
# LOAD PRETRAINED SPEAKER MODEL
# --------------------------------


def load_speaker_model():

    try:
        from speechbrain.inference.speaker import EncoderClassifier
        from speechbrain.utils.fetching import LocalStrategy

        model = EncoderClassifier.from_hparams(
            source="speechbrain/spkrec-ecapa-voxceleb",

            savedir="pretrained_models/spkrec-ecapa-voxceleb",

            run_opts={"device": "cpu"},

            # Copy files instead of creating symlinks
            local_strategy=LocalStrategy.COPY
        )

        return model

    except Exception as e:
        raise RuntimeError(
            f"Speaker Recognition model could not load: {e}"
        ) from e

# --------------------------------
# LOAD REGISTERED SPEAKERS
# --------------------------------

def load_speakers():

    if not os.path.exists(SPEAKER_FILE):
        return {}

    try:
        with open(SPEAKER_FILE, "r") as file:
            return json.load(file)

    except (json.JSONDecodeError, OSError):
        return {}


# --------------------------------
# SAVE SPEAKER DATA
# --------------------------------

def save_speakers(speakers):

    with open(SPEAKER_FILE, "w") as file:
        json.dump(speakers, file, indent=4)


# --------------------------------
# CONVERT AUDIO INTO EMBEDDING
# --------------------------------

def get_embedding(audio_bytes, model):

    # Read recorded audio
    audio, sample_rate = sf.read(
        io.BytesIO(audio_bytes)
    )

    # Convert stereo audio to mono
    if audio.ndim == 2:
        audio = np.mean(audio, axis=1)

    # Convert audio to float32
    audio = audio.astype(np.float32)

    # Check for empty audio
    if len(audio) == 0:
        raise ValueError("Audio recording is empty.")

    # --------------------------------
    # RESAMPLE AUDIO USING PYTORCH
    # No SciPy required
    # --------------------------------

    if sample_rate != 16000:

        waveform = torch.tensor(
            audio,
            dtype=torch.float32
        ).unsqueeze(0)

        new_length = int(
            len(audio) * 16000 / sample_rate
        )

        waveform = torch.nn.functional.interpolate(
            waveform.unsqueeze(0),
            size=new_length,
            mode="linear",
            align_corners=False
        ).squeeze(0)

        audio = waveform.squeeze(0).numpy()

        sample_rate = 16000

    # --------------------------------
    # CHECK AUDIO DURATION
    # --------------------------------

    if len(audio) < sample_rate * 2:
        raise ValueError(
            "Please record at least 2 seconds of speech."
        )

    # --------------------------------
    # CONVERT AUDIO TO TENSOR
    # --------------------------------

    waveform = torch.tensor(
        audio,
        dtype=torch.float32
    ).unsqueeze(0)

    # --------------------------------
    # GENERATE SPEAKER EMBEDDING
    # --------------------------------

    with torch.no_grad():

        embedding = model.encode_batch(waveform)

    embedding = embedding.squeeze().cpu().numpy()

    # --------------------------------
    # NORMALIZE EMBEDDING
    # --------------------------------

    embedding = embedding / (
        np.linalg.norm(embedding) + 1e-10
    )

    return embedding


# --------------------------------
# REGISTER A NEW SPEAKER
# --------------------------------


# --------------------------------
# REGISTER / UPDATE SPEAKER
# Avoid duplicate names due to case
# --------------------------------

def register_speaker(name, audio_bytes, model):

    name = name.strip()

    if not name:
        raise ValueError("Please enter a speaker name.")

    # Generate embedding from the new recording
    new_embedding = get_embedding(audio_bytes, model)

    # Load existing speaker profiles
    speakers = load_speakers()

    # Find existing name without case sensitivity
    existing_name = None

    for saved_name in speakers:
        if saved_name.casefold() == name.casefold():
            existing_name = saved_name
            break

    if existing_name is not None:

        # Use the original saved name
        name = existing_name

        old_embedding = np.array(
            speakers[name],
            dtype=np.float32
        )

        # Combine previous and new embeddings
        combined_embedding = (
            old_embedding + new_embedding
        ) / 2.0

        # Normalize combined embedding
        combined_embedding = combined_embedding / (
            np.linalg.norm(combined_embedding) + 1e-10
        )

        speakers[name] = combined_embedding.tolist()

    else:

        # Save a new speaker profile
        speakers[name] = new_embedding.tolist()

    save_speakers(speakers)

    return name

# --------------------------------
# IDENTIFY A SPEAKER
# --------------------------------

def identify_speaker(
    audio_bytes,
    model,
    threshold=0.35
):

    # Load registered speakers
    speakers = load_speakers()

    if not speakers:
        return "No registered speakers found.", 0.0

    # Generate embedding for test audio
    test_embedding = get_embedding(
        audio_bytes,
        model
    )

    best_name = "Unknown Speaker"
    best_score = -1.0

    # Compare with registered speakers
    for name, stored_embedding in speakers.items():

        stored_embedding = np.array(
            stored_embedding,
            dtype=np.float32
        )

        # Calculate cosine similarity
        score = np.dot(
            test_embedding,
            stored_embedding
        ) / (
            np.linalg.norm(test_embedding)
            * np.linalg.norm(stored_embedding)
            + 1e-10
        )

        if score > best_score:
            best_score = float(score)
            best_name = name

    # Experimental threshold
    if best_score < threshold:
        return "Unknown Speaker", best_score

    return best_name, best_score