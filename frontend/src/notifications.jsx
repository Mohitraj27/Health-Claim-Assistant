import React, { useEffect, useState } from 'react';

const symbols = {
  success: <><circle cx="12" cy="12" r="9" /><path d="m8 12 3 3 5-6" /></>,
  error: <><circle cx="12" cy="12" r="9" /><path d="m9 9 6 6m0-6-6 6" /></>,
  info: <><circle cx="12" cy="12" r="9" /><path d="M12 11v5m0-9v.1" /></>,
  warning: <><path d="m12 3 10 18H2Z" /><path d="M12 9v5m0 3v.1" /></>,
};

function NotificationMessage({ type, message }) {
  return <p className="notification-message">
    <svg className={`message-type ${type}`} width="18" height="18" viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" role="img" aria-label={type}>
      {symbols[type]}
    </svg>
    <span>{message}</span>
  </p>;
}

export default function Notifications({ entries, clear }) {
  const [lastToast, setLastToast] = useState(0);
  const toast = entries.find(entry => entry.id > lastToast);
  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setLastToast(toast.id), 5000);
    return () => clearTimeout(timer);
  }, [toast]);

  return <>
    <button className="notification-trigger" type="button" popoverTarget="notification-list" aria-label={`Notifications (${entries.length})`}>
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true">
        <path d="M5 17h14l-2-3V9a5 5 0 0 0-10 0v5l-2 3ZM10 20a2 2 0 0 0 4 0" />
      </svg><span></span><b>{entries.length}</b>
    </button>
    <section id="notification-list" popover="auto" aria-label="Notification history">
      <div className="notification-heading"><h2>Notifications</h2>
        <button type="button" className="text-button" disabled={!entries.length} onClick={clear}>Clear all</button></div>
      {entries.length ? <ol>{entries.slice().reverse().map(entry => <li key={entry.id}>
        <time dateTime={entry.time.toISOString()}>{entry.time.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</time>
        <NotificationMessage type={entry.type} message={entry.message} />
      </li>)}</ol> : <p className="notification-empty">No notifications this visit.</p>}
    </section>
    {toast && <div className="notification-toast" key={toast.id}>
      <div role={toast.type === 'error' ? 'alert' : 'status'}>
        <NotificationMessage type={toast.type} message={toast.message} /></div>
      <button type="button" className="text-button" aria-label="Dismiss notification" onClick={() => setLastToast(toast.id)}>Close</button>
    </div>}
  </>;
}
