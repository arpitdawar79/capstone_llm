export default function TracePanel({ trace }) {
  if (!trace?.length) {
    return null;
  }

  return (
    <section className="panel">
      <h2>Agent Execution Trace</h2>
      {trace.map((step, idx) => (
        <div className="trace" key={`${step.agent}-${idx}`}>
          <h4>{idx + 1}. {step.agent}</h4>
          <pre>{JSON.stringify(step.output, null, 2)}</pre>
        </div>
      ))}
    </section>
  );
}
