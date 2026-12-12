// Lógica de la interfaz de VozForge (vanilla JS, módulos ES, sin dependencias).

import { api } from "./api.js";
import { Recorder, toWav, WaveformPlayer } from "./audio.js";
import { $, $$, debounce, formatBytes, formatDate, formatTime, h, storage, toast } from "./dom.js";

const EMOTIONS = ["[emocionado]", "[susurrando]", "[triste]", "[riendo]", "[enojado]", "[sarcástico]", "[pausa]", "[grito]"];
const SAMPLES = {
  narracion:
    "Dicen que en las noches más frías del altiplano, cuando el viento silba entre los cerros, se escucha una melodía que nadie sabe de dónde viene. Los abuelos cuentan que es el lago Titicaca recordando a los que se fueron.",
  anuncio:
    "¿Buscas el mejor sabor de Juliaca? ¡Ven a probar nuestras truchas a la parrilla! Abrimos todos los días desde las doce. Te esperamos.",
  noticia:
    "Buenas tardes. Las temperaturas en la región Puno descenderán hasta los diez grados bajo cero durante esta semana. Las autoridades recomiendan abrigarse y proteger a los niños y adultos mayores.",
};

const state = {
  providers: [],
  provider: null,
  voices: [],
  voiceId: null,
  voiceName: null,
  cloned: [],
  historyOffset: 0,
  voicesAbort: null,
  clonedBlob: null,
};

const player = new WaveformPlayer({ canvas: $("#waveform"), button: $("#play-btn"), timeLabel: $("#time") });
const recorder = new Recorder();

// ======================================================================
// Navegación
// ======================================================================
function showView(name) {
  $$(".tab").forEach((t) => {
    const active = t.dataset.view === name;
    t.classList.toggle("is-active", active);
    t.setAttribute("aria-selected", String(active));
  });
  $$(".view").forEach((v) => v.classList.toggle("is-active", v.id === `view-${name}`));
  if (name !== "audition") stopAudition();
  if (name === "audition" && !audition.provider) {
    const saved = storage.get("auditionProvider", state.provider);
    const available = state.providers.find((p) => p.id === saved && p.available);
    if (available || state.provider) selectAuditionProvider(available ? saved : state.provider);
  }
  if (name === "history") loadHistory(true);
  if (name === "engines") renderEngines();
  if (name === "clone") loadCloned();
}

// ======================================================================
// Proveedores
// ======================================================================
const currentProvider = () => state.providers.find((p) => p.id === state.provider);

function renderProviderGrid() {
  const grid = $("#provider-grid");
  grid.replaceChildren(
    ...state.providers.map((p) =>
      h(
        "button",
        {
          class: `provider${p.id === state.provider ? " is-active" : ""}`,
          role: "radio",
          "aria-checked": String(p.id === state.provider),
          disabled: !p.available,
          title: p.available ? p.description : p.reason,
          onclick: () => selectProvider(p.id),
        },
        h("span", { class: "dot" }),
        h("strong", {}, p.name.replace(" (local)", "")),
        h("small", {}, p.is_local ? "Local · gratis" : p.requires_key ? "Nube · API key" : "Nube · gratis"),
      ),
    ),
  );
}

async function selectProvider(id) {
  state.provider = id;
  storage.set("provider", id);
  const p = currentProvider();
  const caps = p.capabilities;
  renderProviderGrid();

  // Mostrar solo los controles que el motor soporta
  $$(".slider").forEach((s) => (s.hidden = !caps[s.dataset.cap]));
  $("#subtitles-field").hidden = !caps.subtitles;
  $("#emotion-chips").hidden = !caps.emotion_tags;
  $("#cloned-field").hidden = !caps.voice_cloning;
  const isEdge = id === "edge"; // Edge mide el volumen en %, Fish en dB
  $("#volume").min = isEdge ? -50 : -20;
  $("#volume").max = isEdge ? 50 : 20;
  updateOutputs();

  const savedFormat = storage.get("format", "mp3");
  $("#format").replaceChildren(...caps.formats.map((f) => h("option", { value: f }, f.toUpperCase())));
  $("#format").value = caps.formats.includes(savedFormat) ? savedFormat : caps.formats[0];

  updateCounter();
  $("#account-info").textContent = "";
  if (caps.account_info) loadAccount();
  await loadVoices();
}

async function loadAccount() {
  try {
    const info = await api.account(state.provider);
    const parts = [];
    if (info.credit !== undefined && info.credit !== null) parts.push(`Créditos: ${info.credit}`);
    if (info.tier) parts.push(`Plan: ${info.tier}`);
    if (info.model) parts.push(`Modelo: ${info.model}`);
    $("#account-info").textContent = parts.join(" · ");
  } catch (err) {
    $("#account-info").textContent = `Cuenta: ${err.message}`;
  }
}

// ======================================================================
// Voces
// ======================================================================
function voiceParams(provider, language, q) {
  const params = { q, limit: provider === "fish" ? 60 : 500 };
  // Edge entiende locales completos (es-PE); los demás solo el idioma base (es).
  if (provider === "edge") params.language = language;
  else if (provider !== "elevenlabs") params.language = language.split("-")[0];
  return params;
}

async function loadVoices() {
  const list = $("#voice-list");
  list.replaceChildren(h("div", { class: "empty" }, "Cargando voces…"));
  state.voicesAbort?.abort();
  state.voicesAbort = new AbortController();

  const params = voiceParams(state.provider, $("#language").value, $("#voice-search").value.trim());
  try {
    state.voices = await api.voices(state.provider, params, state.voicesAbort.signal);
    renderVoices();
  } catch (err) {
    if (err.name === "AbortError") return;
    state.voices = [];
    list.replaceChildren(h("div", { class: "empty" }, err.message));
  }
}

function renderVoices() {
  const list = $("#voice-list");
  const saved = storage.get("voices", {})[state.provider];
  const p = currentProvider();

  if (!state.voices.length) {
    const msg = state.provider === "fish"
      ? "Sin resultados. Fish usará su voz por defecto, o busca otra (ej.: narrador)."
      : "No hay voces para este filtro.";
    list.replaceChildren(h("div", { class: "empty" }, msg));
    state.voiceId = null;
    state.voiceName = null;
    return;
  }

  const selected =
    state.voices.find((v) => v.id === state.voiceId) ||
    state.voices.find((v) => v.id === saved) ||
    state.voices.find((v) => v.id === p.default_voice) ||
    state.voices[0];
  setVoice(selected, false);

  list.replaceChildren(
    ...state.voices.map((v) => {
      const meta = [v.language, translateGender(v.gender), v.description].filter(Boolean).join(" · ");
      return h(
        "div",
        {
          class: `voice${v.id === state.voiceId ? " is-selected" : ""}`,
          role: "option",
          "aria-selected": String(v.id === state.voiceId),
          tabindex: "0",
          dataset: { id: v.id },
          onclick: () => setVoice(v),
          onkeydown: (e) => e.key === "Enter" && setVoice(v),
        },
        h("div", { class: "voice-main" }, h("div", { class: "voice-name" }, v.name), h("div", { class: "voice-meta" }, meta)),
        v.preview_url &&
          h("button", {
            class: "voice-preview",
            title: "Escuchar muestra",
            "aria-label": `Escuchar ${v.name}`,
            onclick: (e) => { e.stopPropagation(); previewVoice(v.preview_url); },
          }, "▶"),
      );
    }),
  );
  list.querySelector(".is-selected")?.scrollIntoView({ block: "nearest" });
}

function setVoice(voice, persist = true) {
  state.voiceId = voice.id;
  state.voiceName = voice.name;
  $$(".voice").forEach((el) => {
    const on = el.dataset.id === voice.id;
    el.classList.toggle("is-selected", on);
    el.setAttribute("aria-selected", String(on));
  });
  if (persist) storage.set("voices", { ...storage.get("voices", {}), [state.provider]: voice.id });
}

const previewAudio = new Audio();
function previewVoice(url) {
  previewAudio.src = url;
  previewAudio.play().catch(() => toast("No se pudo reproducir la muestra.", "error"));
}

const translateGender = (g) => ({ Female: "Femenina", Male: "Masculina", female: "Femenina", male: "Masculina" })[g] || g;

// ======================================================================
// Generación
// ======================================================================
function updateCounter() {
  const max = currentProvider()?.capabilities.max_chars ?? 5000;
  const len = $("#text").value.length;
  $("#char-counter").textContent = `${len.toLocaleString("es-PE")} / ${max.toLocaleString("es-PE")}`;
  $("#char-counter").classList.toggle("over", len > max);
}

function updateOutputs() {
  $("#speed-out").textContent = `${Number($("#speed").value).toFixed(2)}×`;
  $("#pitch-out").textContent = `${$("#pitch").value} Hz`;
  $("#volume-out").textContent = `${$("#volume").value}${state.provider === "edge" ? " %" : " dB"}`;
  $("#temperature-out").textContent = Number($("#temperature").value).toFixed(2);
}

async function generate() {
  const text = $("#text").value.trim();
  if (!text) return toast("Escribe algún texto primero.", "error");
  const p = currentProvider();
  if (!p?.available) return toast("Elige un motor disponible.", "error");

  const caps = p.capabilities;
  const clonedId = caps.voice_cloning ? $("#cloned-voice").value || null : null;
  const payload = {
    text,
    provider: p.id,
    voice_id: state.voiceId,
    voice_name: clonedId ? `${$("#cloned-voice").selectedOptions[0].textContent} (clonada)` : state.voiceName,
    cloned_voice_id: clonedId,
    language: p.id === "chatterbox" ? $("#language").value.split("-")[0] || null : null,
    speed: Number($("#speed").value),
    pitch: caps.pitch ? Number($("#pitch").value) : 0,
    volume: caps.volume ? Number($("#volume").value) : 0,
    temperature: caps.temperature ? Number($("#temperature").value) : null,
    format: $("#format").value,
    subtitles: caps.subtitles && $("#subtitles").checked,
  };

  const button = $("#generate-btn");
  button.disabled = true;
  button.classList.add("loading");
  $(".btn-label", button).textContent = p.is_local ? "Generando en tu PC" : "Generando";

  try {
    const res = await api.synthesize(payload);
    showResult(res);
    if (caps.account_info && !res.cached) loadAccount();
  } catch (err) {
    toast(err.message, "error");
  } finally {
    button.disabled = false;
    button.classList.remove("loading");
    $(".btn-label", button).textContent = "Generar voz";
  }
}

async function showResult({ generation: g, cached, elapsed_ms, notes }) {
  $("#result").hidden = false;
  const providerName = state.providers.find((p) => p.id === g.provider)?.name ?? g.provider;
  $("#result-info").textContent = [
    providerName,
    g.voice_name,
    g.format.toUpperCase(),
    formatBytes(g.size_bytes),
    cached ? "desde caché ⚡" : `${(elapsed_ms / 1000).toFixed(1)} s`,
  ].filter(Boolean).join(" · ");

  $("#download-audio").href = `${g.audio_url}?download=true`;
  $("#download-srt").hidden = !g.subtitles_url;
  if (g.subtitles_url) $("#download-srt").href = g.subtitles_url;
  $("#result-notes").replaceChildren(...notes.map((n) => h("li", {}, n)));

  await player.load(g.audio_url);
  player.play();
  $("#result").scrollIntoView({ behavior: "smooth", block: "nearest" });
}

// ======================================================================
// Probar voces: misma frase con todas las voces, favoritas y "usar"
// ======================================================================
const AUDITION_TEXT =
  "Hola, bienvenidos a este tutorial. Hoy vamos a aprender paso a paso cómo configurar nuestro proyecto desde cero.";
const audition = { provider: null, voices: [], cards: [], abort: null, token: 0, playing: null };
const auditionAudio = new Audio();
const favoriteKey = (v) => `${v.provider}:${v.id}`;
const favorites = () => storage.get("favorites", []);
const isFavorite = (v) => favorites().some((f) => favoriteKey(f) === favoriteKey(v));

function renderAuditionProviders() {
  $("#aud-providers").replaceChildren(
    ...state.providers.filter((p) => p.available).map((p) =>
      h(
        "button",
        {
          class: `provider${p.id === audition.provider ? " is-active" : ""}`,
          role: "radio",
          "aria-checked": String(p.id === audition.provider),
          onclick: () => selectAuditionProvider(p.id),
        },
        h("span", { class: "dot" }),
        h("strong", {}, p.name.replace(" (local)", "")),
        h("small", {}, p.is_local ? "Local · gratis" : p.requires_key ? "Nube · API key" : "Nube · gratis"),
      ),
    ),
  );
}

async function selectAuditionProvider(id) {
  stopAudition();
  audition.provider = id;
  storage.set("auditionProvider", id);
  renderAuditionProviders();
  await loadAuditionVoices();
}

async function loadAuditionVoices() {
  const grid = $("#aud-grid");
  grid.replaceChildren(h("div", { class: "empty" }, "Cargando voces…"));
  audition.abort?.abort();
  audition.abort = new AbortController();
  const params = voiceParams(audition.provider, $("#aud-language").value, $("#aud-search").value.trim());
  try {
    audition.voices = await api.voices(audition.provider, params, audition.abort.signal);
  } catch (err) {
    if (err.name === "AbortError") return;
    audition.voices = [];
    grid.replaceChildren(h("div", { class: "empty" }, err.message));
    $("#aud-count").textContent = "";
    return;
  }
  // El filtro de género solo tiene sentido si el motor informa el género de sus voces
  $("#aud-gender").hidden = !audition.voices.some((v) => v.gender);
  renderAuditionGrid();
}

function renderAuditionGrid() {
  stopAudition();
  const gender = $("#aud-gender").hidden ? "" : $("#aud-gender").value;
  const voices = audition.voices.filter((v) => !gender || v.gender?.toLowerCase() === gender);
  audition.cards = voices.map((v) => ({ voice: v, card: auditionCard(v) }));
  $("#aud-count").textContent = `${voices.length} ${voices.length === 1 ? "voz" : "voces"}`;
  $("#aud-grid").replaceChildren(
    ...(audition.cards.length
      ? audition.cards.map((c) => c.card)
      : [h("div", { class: "empty" }, "No hay voces para este filtro.")]),
  );
  renderFavorites();
}

function renderFavorites() {
  const favs = favorites();
  $("#aud-favorites-panel").hidden = !favs.length;
  $("#aud-favorites").replaceChildren(...favs.map((v) => auditionCard(v, true)));
}

function auditionCard(voice, showProvider = false) {
  const providerName = state.providers.find((p) => p.id === voice.provider)?.name ?? voice.provider;
  const meta = [showProvider && providerName, voice.language, translateGender(voice.gender), voice.description]
    .filter(Boolean)
    .join(" · ");
  const status = h("span", { class: "aud-status" });
  const fav = h("button", {
    class: `aud-fav${isFavorite(voice) ? " is-on" : ""}`,
    title: "Favorita",
    "aria-label": `Marcar ${voice.name} como favorita`,
    "aria-pressed": String(isFavorite(voice)),
    onclick: () => toggleFavorite(voice),
  }, "★");
  const card = h(
    "article",
    { class: "aud-card", dataset: { key: favoriteKey(voice) } },
    h("button", {
      class: "aud-play",
      "aria-label": `Escuchar ${voice.name}`,
      onclick: () => (audition.playing === card ? stopAudition() : playSingle(voice, card)),
    }, h("span", { class: "aud-icon" })),
    h("div", { class: "aud-info" }, h("strong", { title: voice.name }, voice.name), h("small", { title: meta }, meta), status),
    h(
      "div",
      { class: "aud-actions" },
      fav,
      h("button", { class: "btn ghost small", onclick: () => useVoice(voice) }, "Usar"),
    ),
  );
  card.status = status;
  return card;
}

function toggleFavorite(voice) {
  const key = favoriteKey(voice);
  const favs = favorites();
  const next = favs.some((f) => favoriteKey(f) === key)
    ? favs.filter((f) => favoriteKey(f) !== key)
    : [...favs, { id: voice.id, name: voice.name, provider: voice.provider, language: voice.language,
        gender: voice.gender, description: voice.description, preview_url: voice.preview_url }];
  storage.set("favorites", next);
  $$(`.aud-card[data-key="${CSS.escape(key)}"] .aud-fav`).forEach((b) => {
    const on = next.some((f) => favoriteKey(f) === key);
    b.classList.toggle("is-on", on);
    b.setAttribute("aria-pressed", String(on));
  });
  renderFavorites();
}

function markPlaying(card, mode) {
  if (audition.playing && audition.playing !== card) audition.playing.classList.remove("is-loading", "is-playing");
  audition.playing = card;
  if (!card) return;
  card.classList.toggle("is-loading", mode === "loading");
  card.classList.toggle("is-playing", mode === "playing");
}

function stopAudition() {
  audition.token++;
  auditionAudio.pause();
  markPlaying(null);
  $("#aud-play-all").disabled = false;
}

/** Reproduce una voz y espera a que termine. Devuelve false si falló. */
async function playVoice(voice, card, token) {
  markPlaying(card, "loading");
  const official = $("#aud-official").checked && voice.preview_url;
  try {
    let url = voice.preview_url;
    if (!official) {
      const text = $("#aud-text").value.trim();
      if (!text) throw new Error("Escribe una frase de prueba.");
      const res = await api.synthesize({
        text, provider: voice.provider, voice_id: voice.id, voice_name: voice.name, preview: true, format: "mp3",
      });
      url = res.generation.audio_url;
    }
    if (token !== audition.token) return true;
    card.status.textContent = official ? "muestra oficial" : "tu frase";
    card.status.classList.remove("error");
    auditionAudio.src = url;
    markPlaying(card, "playing");
    const finished = new Promise((resolve) => {
      const ctrl = new AbortController();
      const done = () => { ctrl.abort(); resolve(); };
      for (const ev of ["ended", "pause", "error"]) auditionAudio.addEventListener(ev, done, { signal: ctrl.signal });
    });
    await auditionAudio.play();
    await finished;
    return true;
  } catch (err) {
    card.status.textContent = err.message || "No se pudo reproducir.";
    card.status.classList.add("error");
    return false;
  } finally {
    if (audition.playing === card) markPlaying(null);
  }
}

async function playSingle(voice, card) {
  stopAudition();
  await playVoice(voice, card, audition.token);
}

async function playAll() {
  stopAudition();
  const token = audition.token;
  $("#aud-play-all").disabled = true;
  let failures = 0;
  for (const { voice, card } of audition.cards) {
    if (token !== audition.token) return;
    card.scrollIntoView({ block: "nearest", behavior: "smooth" });
    failures = (await playVoice(voice, card, token)) ? 0 : failures + 1;
    if (failures >= 2) {
      toast("Se detuvo la reproducción: varias voces fallaron seguidas. Revisa el mensaje en la tarjeta.", "error");
      break;
    }
    await new Promise((r) => setTimeout(r, 350)); // respiro entre voces para distinguirlas
  }
  if (token === audition.token) $("#aud-play-all").disabled = false;
}

async function useVoice(voice) {
  stopAudition();
  const provider = state.providers.find((p) => p.id === voice.provider);
  if (!provider?.available) return toast(`${voice.provider} no está disponible ahora.`, "error");
  storage.set("voices", { ...storage.get("voices", {}), [voice.provider]: voice.id });
  state.voiceId = voice.id;
  showView("generate");
  await selectProvider(voice.provider);
  // Si la voz no está en la lista actual (búsqueda o idioma distinto), la agregamos al inicio
  if (!state.voices.some((v) => v.id === voice.id)) {
    state.voices = [{ ...voice, tags: voice.tags ?? [] }, ...state.voices];
    state.voiceId = voice.id;
    renderVoices();
  }
  toast(`Voz “${voice.name}” lista para generar.`);
}

function initAudition() {
  $("#aud-language").replaceChildren(...[...$("#language").options].map((o) => o.cloneNode(true)));
  $("#aud-language").value = storage.get("auditionLanguage", "es");
  $("#aud-text").value = storage.get("auditionText", AUDITION_TEXT);
}

// ======================================================================
// Clonación
// ======================================================================
async function loadCloned() {
  try {
    state.cloned = await api.clonedVoices();
  } catch (err) {
    toast(err.message, "error");
    return;
  }
  const select = $("#cloned-voice");
  const previous = select.value;
  select.replaceChildren(
    h("option", { value: "" }, "— Ninguna —"),
    ...state.cloned.map((v) => h("option", { value: v.id }, v.name)),
  );
  select.value = state.cloned.some((v) => v.id === previous) ? previous : "";

  const list = $("#cloned-list");
  if (!state.cloned.length) {
    list.replaceChildren(h("li", { class: "empty" }, "Aún no tienes voces. Graba o sube una muestra."));
    return;
  }
  list.replaceChildren(
    ...state.cloned.map((v) =>
      h(
        "li",
        { class: "cloned-item" },
        h("header", {}, h("strong", {}, v.name), h("span", { class: "item-meta" }, formatBytes(v.size_bytes))),
        v.transcript && h("p", { class: "item-text muted" }, `“${v.transcript}”`),
        h("audio", { controls: true, preload: "none", src: v.audio_url }),
        h(
          "div",
          { class: "item-actions" },
          h("button", { class: "btn ghost small", onclick: () => useClonedVoice(v.id) }, "Usar para generar"),
          h("button", { class: "btn ghost small danger", onclick: () => deleteCloned(v) }, "Eliminar"),
        ),
      ),
    ),
  );
}

function useClonedVoice(id) {
  const target = state.providers.find((p) => p.capabilities.voice_cloning && p.available);
  if (!target) {
    return toast("Activa Fish Audio (API key) o Chatterbox (local) para usar voces clonadas.", "error");
  }
  showView("generate");
  if (!currentProvider()?.capabilities.voice_cloning) selectProvider(target.id);
  $("#cloned-voice").value = id;
  toast(`Voz lista. Escribe tu texto y genera con ${currentProvider().name}.`);
}

async function deleteCloned(voice) {
  if (!confirm(`¿Eliminar la voz “${voice.name}”?`)) return;
  try {
    await api.deleteClonedVoice(voice.id);
    toast("Voz eliminada.");
    loadCloned();
  } catch (err) {
    toast(err.message, "error");
  }
}

function setCloneSample(blob, transcript) {
  state.clonedBlob = blob;
  const preview = $("#clone-preview");
  preview.src = URL.createObjectURL(blob);
  preview.hidden = false;
  if (transcript && !$("#clone-transcript").value.trim()) $("#clone-transcript").value = transcript;
  updateCloneSubmit();
}

function updateCloneSubmit() {
  $("#clone-submit").disabled = !(state.clonedBlob && $("#clone-name").value.trim() && $("#clone-consent").checked);
}

let recTimer;
async function toggleRecording() {
  const button = $("#record-btn");
  if (!recorder.startedAt) {
    try {
      await recorder.start();
    } catch {
      return toast("No se pudo acceder al micrófono. Revisa los permisos del navegador.", "error");
    }
    button.classList.add("recording");
    $("#record-label").textContent = "Detener";
    recTimer = setInterval(() => {
      const s = recorder.elapsed();
      $("#rec-time").textContent = formatTime(s);
      if (s >= 45) toggleRecording(); // tope: las muestras largas no mejoran el resultado
    }, 250);
    return;
  }
  clearInterval(recTimer);
  button.classList.remove("recording");
  $("#record-label").textContent = "Grabar de nuevo";
  try {
    const { blob, duration } = await recorder.stop();
    if (duration < 5) toast("Muestra muy corta: intenta grabar al menos 10 segundos.", "error");
    setCloneSample(blob, $("#clone-script").textContent.replace(/\s+/g, " ").trim());
  } catch {
    toast("No se pudo procesar la grabación.", "error");
  }
}

async function handleCloneFile(file) {
  if (!file) return;
  if (file.size > 15 * 1024 * 1024) return toast("El archivo supera 15 MB.", "error");
  try {
    const { blob, duration } = await toWav(await file.arrayBuffer());
    if (duration > 60) toast("Consejo: 10–30 s de audio limpio dan mejores resultados que muestras largas.");
    setCloneSample(blob);
  } catch {
    setCloneSample(file); // el navegador no lo decodifica: lo enviamos tal cual y el servidor valida
  }
}

async function submitClone(event) {
  event.preventDefault();
  const form = new FormData();
  form.append("name", $("#clone-name").value.trim());
  form.append("transcript", $("#clone-transcript").value.trim());
  form.append("consent", String($("#clone-consent").checked));
  form.append("audio", state.clonedBlob, "muestra.wav");

  const button = $("#clone-submit");
  button.disabled = true;
  try {
    await api.createClonedVoice(form);
    toast("¡Voz guardada! Úsala con Fish Audio o Chatterbox.");
    $("#clone-form").reset();
    $("#clone-preview").hidden = true;
    state.clonedBlob = null;
    $("#rec-time").textContent = "0:00";
    $("#record-label").textContent = "Grabar";
    await loadCloned();
  } catch (err) {
    toast(err.message, "error");
  } finally {
    updateCloneSubmit();
  }
}

// ======================================================================
// Historial
// ======================================================================
const PAGE = 20;
async function loadHistory(reset = false) {
  if (reset) state.historyOffset = 0;
  const list = $("#history-list");
  try {
    const { items, total } = await api.history(PAGE, state.historyOffset);
    const nodes = items.map(historyItem);
    if (reset) list.replaceChildren(...nodes);
    else list.append(...nodes);
    state.historyOffset += items.length;
    $("#history-total").textContent = `${total} audio${total === 1 ? "" : "s"}`;
    $("#history-more").hidden = state.historyOffset >= total;
    if (!total) list.replaceChildren(h("li", { class: "empty" }, "Todavía no generaste audios."));
  } catch (err) {
    toast(err.message, "error");
  }
}

function historyItem(g) {
  const providerName = state.providers.find((p) => p.id === g.provider)?.name ?? g.provider;
  const item = h(
    "li",
    { class: "history-item" },
    h(
      "header",
      {},
      h("span", { class: "badge accent" }, providerName),
      h("span", { class: "item-meta" }, `${g.voice_name ?? "voz por defecto"} · ${formatDate(g.created_at)}`),
    ),
    h("p", { class: "item-text" }, g.text),
    h("audio", { controls: true, preload: "none", src: g.audio_url }),
    h(
      "div",
      { class: "item-actions" },
      h("a", { class: "btn ghost small", href: `${g.audio_url}?download=true` }, `Descargar ${g.format.toUpperCase()}`),
      g.subtitles_url && h("a", { class: "btn ghost small", href: g.subtitles_url }, "SRT"),
      h("button", {
        class: "btn ghost small",
        onclick: () => { $("#text").value = g.text; updateCounter(); showView("generate"); },
      }, "Reusar texto"),
      h("button", {
        class: "btn ghost small danger",
        onclick: async () => {
          try {
            await api.deleteGeneration(g.id);
            item.remove();
            toast("Audio eliminado.");
          } catch (err) {
            toast(err.message, "error");
          }
        },
      }, "Eliminar"),
    ),
  );
  return item;
}

// ======================================================================
// Motores
// ======================================================================
function renderEngines() {
  const capLabels = {
    voice_cloning: "Clonación", subtitles: "Subtítulos", pitch: "Tono", emotion_tags: "Emociones",
    voice_search: "Búsqueda", temperature: "Expresividad",
  };
  $("#engines").replaceChildren(
    ...state.providers.map((p) =>
      h(
        "article",
        { class: "engine" },
        h("header", {}, h("h3", {}, p.name), h("span", { class: `status ${p.available ? "on" : "off"}` }, p.available ? "activo" : "inactivo")),
        h("p", {}, p.description),
        !p.available && h("p", { class: "reason" }, p.reason),
        h(
          "div",
          { class: "caps" },
          h("span", { class: "badge" }, p.is_local ? "local" : "nube"),
          h("span", { class: "badge" }, p.capabilities.formats.join(" / ")),
          h("span", { class: "badge" }, `máx ${p.capabilities.max_chars.toLocaleString("es-PE")} car.`),
          ...Object.entries(capLabels).filter(([k]) => p.capabilities[k]).map(([, label]) => h("span", { class: "badge accent" }, label)),
        ),
        h("a", { href: p.homepage, target: "_blank", rel: "noopener" }, "Sitio oficial ↗"),
      ),
    ),
  );
}

// ======================================================================
// Arranque
// ======================================================================
function restoreSettings() {
  for (const id of ["speed", "pitch", "volume", "temperature"]) {
    const value = storage.get(id, null);
    if (value !== null) $(`#${id}`).value = value;
  }
  $("#language").value = storage.get("language", "es");
  $("#subtitles").checked = storage.get("subtitles", false);
  $("#text").value = storage.get("draft", "");
}

function bindEvents() {
  $$(".tab").forEach((t) => t.addEventListener("click", () => showView(t.dataset.view)));
  $("#text").addEventListener("input", debounce(() => storage.set("draft", $("#text").value), 400));
  $("#text").addEventListener("input", updateCounter);
  $("#clear-text").addEventListener("click", () => { $("#text").value = ""; storage.set("draft", ""); updateCounter(); });
  $$("[data-sample]").forEach((b) =>
    b.addEventListener("click", () => { $("#text").value = SAMPLES[b.dataset.sample]; updateCounter(); }),
  );

  const chips = $("#emotion-chips");
  chips.append(...EMOTIONS.map((tag) => h("button", { class: "chip", type: "button", onclick: () => insertAtCursor(`${tag} `) }, tag)));

  for (const id of ["speed", "pitch", "volume", "temperature"]) {
    $(`#${id}`).addEventListener("input", () => { updateOutputs(); storage.set(id, $(`#${id}`).value); });
  }
  $("#format").addEventListener("change", () => storage.set("format", $("#format").value));
  $("#subtitles").addEventListener("change", () => storage.set("subtitles", $("#subtitles").checked));
  $("#language").addEventListener("change", () => { storage.set("language", $("#language").value); loadVoices(); });
  $("#voice-search").addEventListener("input", debounce(loadVoices, 350));
  $("#generate-btn").addEventListener("click", generate);
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter" && $("#view-generate").classList.contains("is-active")) generate();
  });

  $("#record-btn").addEventListener("click", toggleRecording);
  $("#clone-file").addEventListener("change", (e) => handleCloneFile(e.target.files[0]));
  $("#clone-name").addEventListener("input", updateCloneSubmit);
  $("#clone-consent").addEventListener("change", updateCloneSubmit);
  $("#clone-form").addEventListener("submit", submitClone);
  $("#history-more").addEventListener("click", () => loadHistory(false));

  $("#aud-language").addEventListener("change", () => {
    storage.set("auditionLanguage", $("#aud-language").value);
    loadAuditionVoices();
  });
  $("#aud-gender").addEventListener("change", renderAuditionGrid);
  $("#aud-search").addEventListener("input", debounce(loadAuditionVoices, 350));
  $("#aud-text").addEventListener("input", debounce(() => storage.set("auditionText", $("#aud-text").value), 400));
  $("#aud-play-all").addEventListener("click", playAll);
  $("#aud-stop").addEventListener("click", stopAudition);
}

function insertAtCursor(snippet) {
  const ta = $("#text");
  const { selectionStart: start, selectionEnd: end, value } = ta;
  ta.value = value.slice(0, start) + snippet + value.slice(end);
  ta.focus();
  ta.selectionStart = ta.selectionEnd = start + snippet.length;
  updateCounter();
}

async function init() {
  restoreSettings();
  initAudition();
  bindEvents();
  updateOutputs();
  try {
    state.providers = await api.providers();
  } catch (err) {
    toast(err.message, "error");
    return;
  }
  const saved = storage.get("provider", "edge");
  const initial = state.providers.find((p) => p.id === saved && p.available) || state.providers.find((p) => p.available);
  if (!initial) return toast("No hay motores disponibles. Revisa el README.", "error");
  await selectProvider(initial.id);
  loadCloned();
}

init();
