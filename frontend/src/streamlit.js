import { Streamlit } from 'streamlit-component-lib';

let ready = false;
let current = null;
const queue = [];

function sendNext() {
  if (!ready || current || !queue.length) return;
  current = queue.shift();
  current.timer = setTimeout(() => {
    const request = current;
    current = null;
    request.reject(new Error('The assistant is unavailable. Try again.'));
    sendNext();
  }, 30000);
  Streamlit.setComponentValue({ id: current.id, path: current.path, payload: current.payload ?? null });
}

if (import.meta.env.MODE === 'streamlit') {
  Streamlit.events.addEventListener(Streamlit.RENDER_EVENT, event => {
    ready = true;
    const response = event.detail.args.response;
    if (current && response?.id === current.id) {
      const request = current;
      current = null;
      clearTimeout(request.timer);
      if (response.status === 200) request.resolve(response.data);
      else request.reject(new Error(response.status === 422
        ? 'Check the information entered and try again.'
        : 'The assistant is unavailable. Try again.'));
    }
    sendNext();
  });
  Streamlit.setComponentReady();
  const resize = () => Streamlit.setFrameHeight(Math.ceil(document.body.getBoundingClientRect().height));
  new ResizeObserver(resize).observe(document.body);
  window.addEventListener('load', resize);
}

export function streamlitApi(path, payload, signal) {
  return new Promise((resolve, reject) => {
    const request = { id: crypto.randomUUID(), path, payload, resolve, reject };
    if (signal?.aborted) {
      reject(new DOMException('Request aborted', 'AbortError'));
      return;
    }
    signal?.addEventListener('abort', () => {
      const index = queue.indexOf(request);
      if (index >= 0) queue.splice(index, 1);
      reject(new DOMException('Request aborted', 'AbortError'));
    }, { once: true });
    queue.push(request);
    sendNext();
  });
}
