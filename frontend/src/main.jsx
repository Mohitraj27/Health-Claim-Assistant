import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { indiaDate, matchFilename, nextStep, parseAmount } from './claim.js';
import './style.css';

async function api(path, payload, signal) {
  if (import.meta.env.MODE === 'streamlit') {
    const { streamlitApi } = await import('./streamlit.js');
    return streamlitApi(path, payload, signal);
  }
  const response = await fetch(`/api/${path}`, payload
    ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload), signal }
    : { signal });
  if (!response.ok) throw new Error(response.status === 422 ? 'Check the information entered and try again.' : 'The assistant is unavailable. Try again.');
  return response.json();
}

const intro = () => ({ text: nextStep({}).question });
const inr = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 });

function Assistant({ reset }) {
  const [claim, setClaim] = useState({});
  const [received, setReceived] = useState({});
  const [result, setResult] = useState(null);
  const [messages, setMessages] = useState([intro()]);
  const [instructions, setInstructions] = useState([]);
  const [instructionsError, setInstructionsError] = useState('');
  const [message, setMessage] = useState('');
  const [asking, setAsking] = useState(false);
  const [catalogError, setCatalogError] = useState('');
  const [retry, setRetry] = useState(0);
  const [category, setCategory] = useState(null);
  const [picks, setPicks] = useState([]);
  const [date, setDate] = useState('');
  const [unmatched, setUnmatched] = useState([]);
  const [chips, setChips] = useState([]);
  const log = useRef(null);
  const fileContent = useRef(null);
  const chatController = useRef(null);
  const completionDialog = useRef(null);
  const wasReady = useRef(false);
  const step = nextStep(claim);

  useEffect(() => {
    const controller = new AbortController();
    api('instructions', null, controller.signal).then(setInstructions).catch(error => {
      if (!controller.signal.aborted) setInstructionsError(error.message);
    });
    return () => {
      controller.abort();
      chatController.current?.abort();
    };
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    api('checklist', { claim, received: Object.keys(received) }, controller.signal).then(data => {
      if (!controller.signal.aborted) {
        setResult(data);
        setCatalogError('');
      }
    }).catch(error => {
      if (!controller.signal.aborted) setCatalogError(error.message);
    });
    return () => controller.abort();
  }, [claim, received, retry]);

  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [messages, asking]);

  function choose(value, label) {
    const next = { ...claim, [step.key]: value };
    setClaim(next);
    setChips(prior => [...prior, label]);
    setMessages(prior => [...prior, { text: label, user: true }, { text: nextStep(next)?.question
      ?? 'Your checklist is built. Tick the documents you have, match filenames, or ask what is still missing.' }]);
  }

  async function ask(text, label = text) {
    if (!text.trim() || asking) return;
    setMessage('');
    if (step?.key === 'amount') {
      const amount = parseAmount(text);
      if (amount !== null) return choose(amount, inr.format(amount));
    } else if (step?.options && step.key !== 'flags') {
      const match = step.options.find(option => option.some(value => value.toLowerCase() === text.trim().toLowerCase()));
      if (match) return choose(...match);
    }
    const controller = new AbortController();
    chatController.current = controller;
    setMessages(prior => [...prior, { text: label, user: true }]);
    setAsking(true);
    try {
      const answer = await api('chat', { claim, received: Object.keys(received), message: text }, controller.signal);
      if (!controller.signal.aborted) setMessages(prior => [...prior, { text: answer.answer, citations: answer.citations }]);
    } catch (error) {
      if (!controller.signal.aborted) setMessages(prior => [...prior, { text: error.message, error: true }]);
    } finally {
      if (!controller.signal.aborted) setAsking(false);
    }
  }

  function mark(id, value) {
    setReceived(prior => {
      const updated = { ...prior };
      if (value) updated[id] = value;
      else delete updated[id];
      return updated;
    });
  }

  function addFiles(files) {
    const names = Array.from(files, file => file.name);
    const matched = {};
    const other = [];
    for (const name of names) {
      const id = matchFilename(name, result?.items ?? []);
      if (id && !matched[id] && !received[id]) matched[id] = name;
      else other.push(name);
    }
    setReceived(prior => ({ ...prior, ...matched }));
    setUnmatched(prior => [...prior, ...other]);
  }

  const active = result?.items.filter(item => item.applies) ?? [];
  const categories = [...new Set(active.map(item => item.category))];
  const selectedCategory = categories.includes(category) ? category : categories[0];
  const missing = active.filter(item => item.level === 'required' && !received[item.id]).length;
  const percent = result?.required ? Math.round((result.required - missing) * 100 / result.required) : 0;
  const ready = !catalogError && !step && result?.complete && !missing;

  useEffect(() => {
    if (ready && !wasReady.current && !completionDialog.current.open) {
      completionDialog.current.showModal();
    }
    wasReady.current = Boolean(ready);
  }, [ready]);

  return <>
    <header><div className="wrap header-inner">
      <div><h1>Claim Checklist Assistant</h1><p>Answer a few questions about your health policy and claim. Build a document checklist and see what is still missing.</p></div>
      <span className="pill">Prototype · sample rules · Health Insurance</span>
    </div></header>
    <main className="wrap grid">
      <section className="pane chat" aria-label="Assistant conversation">
        <div className="chat-head"><span className="avatar" aria-hidden="true">✓</span><div><strong>Claim assistant</strong><small>Health Insurance · India</small></div>
          <button type="button" className="button" onClick={reset}>Start over</button></div>
        <div className="log" ref={log} role="log" aria-live="polite">
          {messages.map((entry, index) => <div key={index} className={`message ${entry.user ? 'user' : 'bot'}`} role={entry.error ? 'alert' : undefined}>
            <span className="message-author">{entry.user ? 'You' : 'Assistant'}</span>
            <div>{entry.text}</div>
            {!!entry.citations?.length && <details><summary>Sources ({entry.citations.length})</summary><ul>{entry.citations.map(c => <li key={c.id}><b>{c.id}</b> {c.title} — {c.source}</li>)}</ul></details>}
          </div>)}
          {asking && <div className="message bot">Looking up sample rules…</div>}
        </div>
        <div className="quick">
          {step?.options && <span className="quick-label">{step.key === 'flags' ? 'Select all that apply' : 'Choose an option'}</span>}
          {step?.options?.map(([value, label]) => <button key={value} type="button" className="chip" disabled={asking}
            aria-pressed={step.key === 'flags' ? picks.includes(value) : undefined}
            onClick={() => step.key === 'flags' ? setPicks(prior => prior.includes(value) ? prior.filter(x => x !== value) : [...prior, value]) : choose(value, label)}>{label}</button>)}
          {step?.key === 'flags' && <button className="chip emphasis" disabled={asking} onClick={() => choose(picks, step.options.filter(([value]) => picks.includes(value)).map(([, label]) => label).join(', ') || 'None of these')}>Done</button>}
          {step?.key === 'route' && <button className="chip" disabled={asking} onClick={() => ask('G01', 'Not sure')}>Not sure</button>}
          {step?.key === 'discharge_date' && <div className="date-picker">
            <div className="date-field">
              <label htmlFor="discharge-date">Discharge date</label>
              <input id="discharge-date" type="date" max={indiaDate()} value={date} aria-describedby="date-help" onChange={event => setDate(event.target.value)} />
              <small id="date-help">Choose the date the patient left the hospital.</small>
            </div>
            <button type="button" className="button primary date-confirm" disabled={asking || !date || date > indiaDate()} onClick={() => choose(date, date)}>Confirm date</button>
          </div>}
          {!step && ["What's missing?", 'Show warnings'].map(text => <button className="chip" key={text} disabled={asking} onClick={() => ask(text)}>{text}</button>)}
        </div>
        <form className="composer" onSubmit={event => { event.preventDefault(); ask(message); }}>
          <input aria-label="Message" value={message} maxLength={600} autoComplete="off" onChange={event => setMessage(event.target.value)}
            placeholder={step?.key === 'amount' ? 'Enter an amount, e.g. 1.8 lakh' : 'Ask about a document or rule'} />
          <button className="button primary" disabled={asking || !message.trim()}>Send</button>
        </form>
        <details className="instructions"><summary>How the assistant answers</summary>
          {instructionsError ? <p role="alert">{instructionsError}</p> : <ul>{instructions.map(line => <li key={line}>{line}</li>)}</ul>}
        </details>
      </section>
      <section className="pane file" aria-label="Claim file">
        <div className="file-head">
          <div className="ring" aria-label={`${percent}% of required documents marked received`}>
            <svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="42" /><circle className="progress" cx="50" cy="50" r="42" pathLength="100" strokeDasharray={`${percent} 100`} /></svg><b aria-hidden="true">{percent}%</b>
          </div>
          <div><h2>Your claim file</h2><p>{result ? `${active.length} documents · ${result.required} required · ${missing} missing` : 'Builds as you answer.'}</p>
            <span className={`status ${ready ? 'good' : ''}`}>{catalogError ? 'Checklist unavailable' : !result ? 'Loading checklist' : step || !result.complete ? 'Gathering details' : ready ? 'Required documents marked received' : `${missing} required missing`}</span></div>
        </div>
        {catalogError && <p role="alert">{catalogError} <button className="button" onClick={() => setRetry(n => n + 1)}>Retry</button></p>}
        <div className="answers">{chips.map((label, index) => <span key={index}>{label}</span>)}</div>
        <div className="tabs" role="group" aria-label="Document categories">
          {categories.map(name => <button key={name} type="button" aria-pressed={selectedCategory === name} onClick={() => {
            setCategory(name);
            if (fileContent.current) fileContent.current.scrollTop = 0;
          }}>
            {name} <span className="category-count">{active.filter(item => item.category === name).length}</span>
          </button>)}
        </div>
        <div className="file-content" ref={fileContent}>
          {!!result?.warnings.length && <details className={`warnings ${result.warnings.some(warning => warning.urgent) ? 'urgent' : ''}`}>
            <summary><strong>{result.warnings.length} {result.warnings.length === 1 ? 'warning' : 'warnings'}:</strong>{' '}
              {result.warnings.map(warning => warning.title).join(' · ')}</summary>
            {result.warnings.map(warning => <div className={`flag ${warning.urgent ? 'urgent' : ''}`} key={warning.id}><strong>{warning.title}</strong>{warning.explanation} <small>[{warning.id}]</small></div>)}
          </details>}
          <div className="drop" onDragOver={event => event.preventDefault()} onDrop={event => { event.preventDefault(); addFiles(event.dataTransfer.files); }}>
            <label htmlFor="files">Add files</label><input id="files" type="file" multiple onChange={event => { addFiles(event.target.files); event.target.value = ''; }} />
            {' '}or drop them here. Matching uses filenames only; nothing is uploaded. Review matches before relying on them.
          </div>
          {!!unmatched.length && <div className="unmatched"><b>Files to assign manually</b>{unmatched.map((name, index) => <div key={index}>
            <span>{name}</span> <select aria-label={`Assign ${name}`} value="" onChange={event => {
              const id = event.target.value;
              if (!id) return;
              mark(id, name);
              setUnmatched(prior => prior.filter((_, position) => position !== index));
            }}><option value="">Assign to…</option>{active.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}</select>
          </div>)}</div>}
          {selectedCategory && <section aria-label={`${selectedCategory} documents`}><h3>{selectedCategory}</h3><ul className="documents">{active.filter(item => item.category === selectedCategory).map(item =>
            <li key={item.id}><input type="checkbox" id={item.id} checked={Boolean(received[item.id])} onChange={event => mark(item.id, event.target.checked)} />
              <label htmlFor={item.id}>{item.title} <small className="rule-id">[{item.id}]</small><small>{item.explanation}</small>
                {typeof received[item.id] === 'string' && <small className="filename">{received[item.id]}</small>}</label>
              <span className={`tag ${received[item.id] ? 'good' : item.level}`}>{received[item.id] ? 'Have' : item.level === 'suggested' ? 'Suggested' : 'Missing'}</span></li>)}</ul></section>}
          <p className="note">Sample rules only. Confirm requirements and deadlines with your insurer. Do not enter personal identifiers or medical details.</p>
        </div>
      </section>
    </main>
    <dialog className="completion-dialog" ref={completionDialog} aria-labelledby="completion-title" aria-describedby="completion-message"
      onKeyDown={event => {
        if (event.key === 'Escape') {
          event.preventDefault();
          completionDialog.current.close();
        }
      }}>
      <div className="completion-icon" aria-hidden="true">✓</div>
      <h2 id="completion-title">Your checklist is complete</h2>
      <p id="completion-message">You have marked all required documents as received. Review any warnings and confirm the requirements and deadlines with your insurer before submitting.</p>
      <p className="note">This checklist uses sample rules and does not guarantee claim approval.</p>
      <button type="button" className="button primary" onClick={() => completionDialog.current.close()}>Close</button>
    </dialog>
  </>;
}

function App() {
  const [session, setSession] = useState(0);
  return <Assistant key={session} reset={() => setSession(n => n + 1)} />;
}

createRoot(document.getElementById('root')).render(<App />);
