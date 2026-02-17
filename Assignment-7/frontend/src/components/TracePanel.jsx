import { Activity, ChevronDown, ChevronRight } from "lucide-react";
import { useState } from "react";

export default function TracePanel({ trace }) {
  const [open, setOpen] = useState(false);

  if (!trace?.length) return null;

  return (
    <div className="trace-section">
      <button className="trace-toggle" onClick={() => setOpen(!open)}>
        <Activity size={14} />
        {open ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        Agent Execution Trace ({trace.length} steps)
      </button>

      {open && (
        <div className="trace-steps">
          {trace.map((step, idx) => (
            <div className="trace-step" key={`${step.agent}-${idx}`}>
              <div className="trace-step-header">
                <span className="trace-step-number">{idx + 1}</span>
                <span className="trace-step-name">{step.agent}</span>
              </div>
              <pre>{JSON.stringify(step.output, null, 2)}</pre>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
