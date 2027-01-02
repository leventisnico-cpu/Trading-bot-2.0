"use client";

export default function ErrorPage() {
  return (
    <main className="narrow"><div className="card">
      <h1>Something went wrong</h1>
      <p className="muted">Your last change may not have been saved. Reload and check before trying again.</p>
      <button className="primary" onClick={() => window.location.reload()}>Reload</button>
    </div></main>
  );
}
