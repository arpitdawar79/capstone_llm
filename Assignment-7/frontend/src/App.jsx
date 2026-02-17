import {
    Bot,
    Home,
    MessageSquare,
    Plus,
    Send,
    SlidersHorizontal,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { fetchRecommendations } from "./api";
import PropertyCard from "./components/PropertyCard";
import TracePanel from "./components/TracePanel";

const SUGGESTIONS = [
  {
    label: "Family apartment",
    text: "Looking for a family apartment near metro with parking in Mumbai under 1.8 crore",
  },
  {
    label: "Investment property",
    text: "I want an investment apartment in Bengaluru Whitefield, budget 1.5 crore, need gym and pool",
  },
  {
    label: "Budget home",
    text: "Need a budget 2BHK apartment in Noida or Ghaziabad under 60 lakhs with security and school nearby",
  },
  {
    label: "Luxury villa",
    text: "Looking for a luxury villa in Pune Baner with garden and pool, budget up to 4 crore",
  },
];

const DEFAULT_SETTINGS = {
  budget: "",
  min_bedrooms: "",
  preferred_locality: "",
  property_type: "",
  must_haves: "",
};

export default function App() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [settings, setSettings] = useState(DEFAULT_SETTINGS);
  const [showSettings, setShowSettings] = useState(false);
  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, loading, scrollToBottom]);

  function resetChat() {
    setMessages([]);
    setInput("");
    setSettings(DEFAULT_SETTINGS);
    setShowSettings(false);
  }

  async function sendMessage(text) {
    if (!text.trim() || loading) return;

    const userMsg = { role: "user", content: text.trim() };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);
    setShowSettings(false);

    try {
      const payload = {
        message: text.trim(),
        ...(settings.budget && { budget: Number(settings.budget) }),
        ...(settings.min_bedrooms && {
          min_bedrooms: Number(settings.min_bedrooms),
        }),
        ...(settings.preferred_locality && {
          preferred_locality: settings.preferred_locality,
        }),
        ...(settings.property_type && {
          property_type: settings.property_type,
        }),
        ...(settings.must_haves && {
          must_haves: settings.must_haves
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
        }),
      };

      const data = await fetchRecommendations(payload);

      const botMsg = {
        role: "assistant",
        content: data.summary,
        recommendations: data.recommendations,
        trace: data.trace,
      };
      setMessages((prev) => [...prev, botMsg]);
    } catch (err) {
      const errorMsg = {
        role: "assistant",
        content: null,
        error: err.message || "Something went wrong. Please try again.",
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(e) {
    e.preventDefault();
    sendMessage(input);
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage(input);
    }
  }

  function handleSuggestion(text) {
    sendMessage(text);
  }

  const hasSettings =
    settings.budget ||
    settings.min_bedrooms ||
    settings.preferred_locality ||
    settings.property_type ||
    settings.must_haves;

  return (
    <div className="app-layout">
      {/* Sidebar */}
      <aside className="sidebar">
        <div className="sidebar-header">
          <h2>
            <Home size={18} /> HomeMatch AI
          </h2>
          <p>Agent-based real estate advisor</p>
        </div>

        <button className="new-chat-btn" onClick={resetChat}>
          <Plus size={16} /> New chat
        </button>

        <div className="sidebar-section">
          <h3>Pipeline</h3>
          <div className="sidebar-item">
            <Bot size={14} /> 1. Intake Agent
          </div>
          <div className="sidebar-item">
            <Bot size={14} /> 2. Matching Agent
          </div>
          <div className="sidebar-item">
            <Bot size={14} /> 3. Advisory Agent
          </div>
        </div>

        <div className="sidebar-footer">Multi-agent orchestration pipeline</div>
      </aside>

      {/* Main chat */}
      <main className="chat-main">
        <div className="chat-header">
          <MessageSquare size={16} />
          HomeMatch AI
          <span className="model-badge">3-Agent Pipeline</span>
        </div>

        {/* Messages */}
        <div className="messages-area">
          {messages.length === 0 && !loading ? (
            <div className="welcome-screen">
              <div className="welcome-logo">
                <Home size={24} color="#fff" />
              </div>
              <h1>HomeMatch AI</h1>
              <p>
                Describe what you're looking for in a property. Our multi-agent
                pipeline will analyze your needs, match properties, and provide
                personalized recommendations.
              </p>
              <div className="suggestions">
                {SUGGESTIONS.map((s, i) => (
                  <button
                    key={i}
                    className="suggestion-btn"
                    onClick={() => handleSuggestion(s.text)}
                  >
                    <div className="suggestion-label">{s.label}</div>
                    {s.text}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="messages-container">
              {messages.map((msg, idx) => (
                <div key={idx} className="message">
                  <div className="message-inner">
                    <div
                      className={`message-avatar ${msg.role === "user" ? "user" : "bot"}`}
                    >
                      {msg.role === "user" ? "U" : "AI"}
                    </div>
                    <div className="message-body">
                      <div className="message-role">
                        {msg.role === "user" ? "You" : "HomeMatch AI"}
                      </div>
                      <div className="message-content">
                        {msg.error ? (
                          <div className="error-msg">{msg.error}</div>
                        ) : (
                          <>
                            <p>{msg.content}</p>
                            {msg.recommendations?.length > 0 && (
                              <div className="property-cards">
                                {msg.recommendations.map((item) => (
                                  <PropertyCard
                                    key={item.property.id}
                                    item={item}
                                  />
                                ))}
                              </div>
                            )}
                            {msg.trace && <TracePanel trace={msg.trace} />}
                          </>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              ))}

              {loading && (
                <div className="message">
                  <div className="message-inner">
                    <div className="message-avatar bot">AI</div>
                    <div className="message-body">
                      <div className="message-role">HomeMatch AI</div>
                      <div className="typing-indicator">
                        <span />
                        <span />
                        <span />
                      </div>
                    </div>
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* Input area */}
        <div className="input-area">
          <div className="input-wrapper">
            {showSettings && (
              <div className="settings-popover">
                <label>
                  Budget (INR)
                  <input
                    type="number"
                    placeholder="e.g. 18000000"
                    value={settings.budget}
                    onChange={(e) =>
                      setSettings({ ...settings, budget: e.target.value })
                    }
                  />
                </label>
                <label>
                  Min bedrooms
                  <input
                    type="number"
                    placeholder="e.g. 2"
                    min={1}
                    max={6}
                    value={settings.min_bedrooms}
                    onChange={(e) =>
                      setSettings({ ...settings, min_bedrooms: e.target.value })
                    }
                  />
                </label>
                <label>
                  Preferred locality
                  <input
                    type="text"
                    placeholder="e.g. Andheri West"
                    value={settings.preferred_locality}
                    onChange={(e) =>
                      setSettings({
                        ...settings,
                        preferred_locality: e.target.value,
                      })
                    }
                  />
                </label>
                <label>
                  Property type
                  <select
                    value={settings.property_type}
                    onChange={(e) =>
                      setSettings({
                        ...settings,
                        property_type: e.target.value,
                      })
                    }
                  >
                    <option value="">Any</option>
                    <option value="apartment">Apartment</option>
                    <option value="villa">Villa</option>
                    <option value="studio">Studio</option>
                  </select>
                </label>
                <label>
                  Must-haves (comma separated)
                  <input
                    type="text"
                    placeholder="e.g. parking, gym, security"
                    value={settings.must_haves}
                    onChange={(e) =>
                      setSettings({ ...settings, must_haves: e.target.value })
                    }
                  />
                </label>
              </div>
            )}

            <form onSubmit={handleSubmit}>
              <div className="chat-input-container">
                <textarea
                  ref={inputRef}
                  className="chat-input"
                  placeholder="Describe your ideal property..."
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={handleKeyDown}
                  rows={1}
                  disabled={loading}
                />
                <button
                  type="button"
                  className={`setting-chip ${hasSettings ? "active" : ""}`}
                  onClick={() => setShowSettings(!showSettings)}
                  style={{ marginRight: 8 }}
                  title="Search filters"
                >
                  <SlidersHorizontal size={14} />
                  Filters
                </button>
                <button
                  type="submit"
                  className="send-btn"
                  disabled={!input.trim() || loading}
                >
                  <Send size={16} />
                </button>
              </div>
            </form>

            <div className="input-hint">
              HomeMatch AI runs a 3-agent pipeline: Intake → Matching → Advisory
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
