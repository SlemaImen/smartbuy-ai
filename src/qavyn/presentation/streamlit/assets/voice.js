// The microphone and the spoken replies, both done by the browser: no key and no server of ours.
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
const synth = window.speechSynthesis;
const LOCALES = { en: "en-US", ar: "ar-SA", fr: "fr-FR", de: "de-DE" };
const ERRORS = {
  "not-allowed": "blocked", "service-not-allowed": "blocked", "audio-capture": "no_microphone",
  "no-speech": "nothing_heard", "language-not-supported": "unsupported",
};
const bars = new WeakMap();
let lastSpoken = null; // outlives the bar, so that no reply is read twice by itself

const locale = (lang) =>
  (navigator.languages || []).find((l) => l.toLowerCase().startsWith(lang + "-")) || LOCALES[lang] || lang;

// Chrome cuts long texts: they are read sentence by sentence.
const sentences = (text) => text.match(/[^.!?؟\n]+(?:[.!?؟]+(?!\s|$)[^.!?؟\n]+)*[.!?؟]*/g) || [text];

function voices() {
  const ready = synth.getVoices();
  if (ready.length) return Promise.resolve(ready);
  return new Promise((resolve) => {
    const done = () => resolve(synth.getVoices());
    synth.addEventListener("voiceschanged", done, { once: true });
    setTimeout(done, 1500);
  });
}

function createBar(root) {
  const bar = { data: null, send: null, recognition: null, reading: 0 };
  const mic = root.querySelector(".mic");
  const cancel = root.querySelector(".cancel");
  const listen = root.querySelector(".listen");
  const status = root.querySelector(".status");
  const say = (text) => { status.textContent = text; };

  bar.draw = () => {
    const { labels, busy, text } = bar.data;
    const recording = Boolean(bar.recognition);
    mic.querySelector("span").textContent = recording ? labels.finish : labels.speak;
    mic.classList.toggle("on", recording);
    mic.disabled = busy;
    cancel.querySelector("span").textContent = labels.cancel;
    cancel.hidden = !recording;
    listen.querySelector("span").textContent = bar.reading ? labels.stop : labels.listen;
    listen.classList.toggle("on", Boolean(bar.reading));
    listen.hidden = !synth || !text || recording || (busy && !bar.reading);
  };

  bar.hush = () => {
    if (!bar.reading) return;
    bar.reading = 0;
    synth.cancel();
  };

  bar.read = async () => {
    const { text, lang, labels } = bar.data;
    const turn = Date.now();
    synth.cancel();
    bar.reading = turn;
    say("");
    bar.draw();
    const known = (await voices()).filter((v) => v.lang.toLowerCase().startsWith(lang));
    if (bar.reading !== turn) return;
    const finish = (problem) => {
      if (bar.reading !== turn) return;
      bar.reading = 0;
      if (problem) say(problem);
      bar.draw();
    };
    if (!known.length) return finish(labels.no_voice);
    const wanted = locale(lang);
    const voice = known.find((v) => v.lang.replace("_", "-") === wanted) || known[0];
    const parts = sentences(text).map((s) => s.trim()).filter(Boolean);
    parts.forEach((part, i) => {
      const speech = new SpeechSynthesisUtterance(part);
      speech.voice = voice;
      speech.lang = voice.lang;
      speech.onerror = () => finish("");
      if (i === parts.length - 1) speech.onend = () => finish("");
      synth.speak(speech);
    });
  };

  bar.drop = () => {
    const recognition = bar.recognition;
    bar.recognition = null;
    if (recognition) recognition.abort();
  };

  const record = () => {
    const { labels, lang } = bar.data;
    if (!Recognition || !window.isSecureContext) return say(labels.unsupported);
    bar.hush(); // the microphone must not hear the reply
    const recognition = new Recognition();
    let heard = "", problem = "";
    recognition.lang = locale(lang);
    recognition.interimResults = true;
    recognition.onresult = (event) => {
      if (bar.recognition !== recognition) return;
      heard = Array.from(event.results, (r) => r[0].transcript).join(" ").replace(/\s+/g, " ").trim();
      say(heard);
    };
    recognition.onerror = (event) => { problem = ERRORS[event.error] || "failed"; };
    recognition.onend = () => {
      if (bar.recognition !== recognition) return; // cancelled
      bar.recognition = null;
      if (heard && !problem) bar.send("heard", heard);
      else say(bar.data.labels[problem || "nothing_heard"]);
      bar.draw();
    };
    bar.recognition = recognition;
    say(labels.listening);
    try {
      recognition.start();
    } catch {
      bar.recognition = null;
      say(labels.failed);
    }
    bar.draw();
  };

  mic.onclick = () => (bar.recognition ? bar.recognition.stop() : record());
  cancel.onclick = () => { bar.drop(); say(""); bar.draw(); mic.focus(); };
  listen.onclick = () => {
    if (bar.reading) { bar.hush(); bar.draw(); } else bar.read();
  };
  bar.clear = () => say("");
  return bar;
}

export default function ({ parentElement, data, setTriggerValue }) {
  let bar = bars.get(parentElement);
  if (!bar) bars.set(parentElement, (bar = createBar(parentElement)));
  const before = bar.data;
  bar.data = data;
  bar.send = setTriggerValue;
  parentElement.querySelector(".voice").dir = data.lang === "ar" ? "rtl" : "ltr";
  if (before && before.text !== data.text) bar.hush();
  if (before && before.busy && !data.busy) bar.clear();
  if (data.busy) bar.drop();
  bar.draw();
  if (synth && data.auto && data.auto !== lastSpoken && !data.busy && !bar.recognition) {
    lastSpoken = data.auto;
    bar.read();
  }
  return () => { bar.drop(); bar.hush(); bars.delete(parentElement); };
}
