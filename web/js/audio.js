// Audio en el navegador: reproductor con forma de onda, grabadora y codificador WAV.

import { formatTime } from "./dom.js";

let sharedContext;
const audioContext = () => (sharedContext ??= new (window.AudioContext || window.webkitAudioContext)());

/** Reproductor con forma de onda dibujada en <canvas>. Clic en la onda = saltar. */
export class WaveformPlayer {
  constructor({ canvas, button, timeLabel }) {
    this.canvas = canvas;
    this.button = button;
    this.timeLabel = timeLabel;
    this.audio = new Audio();
    this.peaks = [];
    this.raf = 0;

    button.addEventListener("click", () => this.toggle());
    canvas.addEventListener("click", (e) => this.seek(e));
    this.audio.addEventListener("play", () => { button.classList.add("playing"); this.loop(); });
    this.audio.addEventListener("pause", () => { button.classList.remove("playing"); cancelAnimationFrame(this.raf); this.draw(); });
    this.audio.addEventListener("ended", () => { this.audio.currentTime = 0; this.draw(); });
    this.audio.addEventListener("loadedmetadata", () => this.updateTime());
    new ResizeObserver(() => this.draw()).observe(canvas);
  }

  async load(url) {
    this.audio.pause();
    this.audio.src = url;
    this.peaks = [];
    this.draw();
    try {
      const buffer = await (await fetch(url)).arrayBuffer();
      const decoded = await audioContext().decodeAudioData(buffer);
      this.peaks = computePeaks(decoded, 160);
    } catch {
      this.peaks = []; // si no se puede decodificar, el audio igual se reproduce
    }
    this.draw();
  }

  play() { return this.audio.play().catch(() => {}); }
  toggle() { this.audio.paused ? this.play() : this.audio.pause(); }

  seek(event) {
    if (!this.audio.duration) return;
    const rect = this.canvas.getBoundingClientRect();
    this.audio.currentTime = ((event.clientX - rect.left) / rect.width) * this.audio.duration;
    this.draw();
  }

  loop() {
    this.draw();
    this.updateTime();
    if (!this.audio.paused) this.raf = requestAnimationFrame(() => this.loop());
  }

  updateTime() {
    const { currentTime, duration } = this.audio;
    this.timeLabel.textContent = this.audio.paused && currentTime === 0
      ? formatTime(duration) : formatTime(currentTime);
  }

  draw() {
    const { canvas } = this;
    const ratio = window.devicePixelRatio || 1;
    const width = canvas.clientWidth * ratio;
    const height = canvas.clientHeight * ratio;
    if (!width) return;
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    const styles = getComputedStyle(document.documentElement);
    const accent = styles.getPropertyValue("--accent").trim();
    const idle = styles.getPropertyValue("--surface-3").trim();
    const progress = this.audio.duration ? this.audio.currentTime / this.audio.duration : 0;

    ctx.clearRect(0, 0, width, height);
    const peaks = this.peaks.length ? this.peaks : new Array(160).fill(0.04);
    const bar = width / peaks.length;
    peaks.forEach((peak, i) => {
      const barHeight = Math.max(2 * ratio, peak * height * 0.92);
      ctx.fillStyle = i / peaks.length < progress ? accent : idle;
      ctx.fillRect(i * bar + bar * 0.2, (height - barHeight) / 2, Math.max(1, bar * 0.6), barHeight);
    });
  }
}

function computePeaks(buffer, count) {
  const data = buffer.getChannelData(0);
  const size = Math.floor(data.length / count) || 1;
  const peaks = [];
  let max = 0;
  for (let i = 0; i < count; i++) {
    let peak = 0;
    for (let j = i * size; j < (i + 1) * size && j < data.length; j += 8) peak = Math.max(peak, Math.abs(data[j]));
    peaks.push(peak);
    max = Math.max(max, peak);
  }
  return peaks.map((p) => p / (max || 1));
}

/** Grabadora de micrófono que entrega WAV mono 24 kHz (formato que todos los motores aceptan). */
export class Recorder {
  async start() {
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 },
    });
    this.chunks = [];
    this.mediaRecorder = new MediaRecorder(this.stream);
    this.mediaRecorder.ondataavailable = (e) => e.data.size && this.chunks.push(e.data);
    this.mediaRecorder.start();
    this.startedAt = performance.now();
  }

  elapsed() { return this.startedAt ? (performance.now() - this.startedAt) / 1000 : 0; }

  async stop() {
    const stopped = new Promise((resolve) => (this.mediaRecorder.onstop = resolve));
    this.mediaRecorder.stop();
    await stopped;
    this.stream.getTracks().forEach((t) => t.stop());
    this.startedAt = 0;
    const blob = new Blob(this.chunks, { type: this.mediaRecorder.mimeType });
    return toWav(await blob.arrayBuffer());
  }
}

/** Decodifica cualquier audio que entienda el navegador y lo re-codifica a WAV PCM16 mono. */
export async function toWav(arrayBuffer, sampleRate = 24000) {
  const decoded = await audioContext().decodeAudioData(arrayBuffer);
  const frames = Math.ceil(decoded.duration * sampleRate);
  const offline = new OfflineAudioContext(1, frames, sampleRate);
  const source = offline.createBufferSource();
  source.buffer = decoded;
  source.connect(offline.destination);
  source.start();
  const rendered = await offline.startRendering();
  return { blob: encodeWav(rendered.getChannelData(0), sampleRate), duration: decoded.duration };
}

function encodeWav(samples, sampleRate) {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);
  const writeStr = (offset, str) => [...str].forEach((c, i) => view.setUint8(offset + i, c.charCodeAt(0)));
  writeStr(0, "RIFF");
  view.setUint32(4, 36 + samples.length * 2, true);
  writeStr(8, "WAVE");
  writeStr(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // mono
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, "data");
  view.setUint32(40, samples.length * 2, true);
  let offset = 44;
  for (const s of samples) {
    const clamped = Math.max(-1, Math.min(1, s));
    view.setInt16(offset, clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff, true);
    offset += 2;
  }
  return new Blob([view], { type: "audio/wav" });
}
