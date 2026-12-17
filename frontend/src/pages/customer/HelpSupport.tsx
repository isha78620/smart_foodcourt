
import React, { useState } from "react";
import { Link } from "react-router-dom";
import axios from "axios";
import {
  Search,
  CircleHelp,
  ShoppingBag,
  CreditCard,
  Truck,
  UserRound,
  Store,
  MessageCircle,
  Mail,
  Phone,
  ArrowRight,
  Headphones,
  Send,
  ShieldCheck,
  Clock,
  ChevronRight,
} from "lucide-react";
import { API_URL } from "../../services/api";
import "./HelpSupport.css";

const helpTopics = [
  {
    title: "Account & Login",
    description: "Get help with your account, registration and login.",
    icon: UserRound,
    color: "account",
    questions: [
      "How do I create an account?",
      "How do I verify my email?",
      "What if I cannot log in?",
    ],
  },
  {
    title: "Food & Orders",
    description: "Everything about menus, carts and placing orders.",
    icon: ShoppingBag,
    color: "orders",
    questions: [
      "How do I place an order?",
      "Where can I see my orders?",
      "Can I cancel my order?",
    ],
  },
  {
    title: "Payments",
    description: "Find answers about payments and transactions.",
    icon: CreditCard,
    color: "payments",
    questions: [
      "Which payment methods are available?",
      "What if my payment fails?",
      "How can I check payment status?",
    ],
  },
  {
    title: "Delivery & Tracking",
    description: "Track your food and understand delivery updates.",
    icon: Truck,
    color: "delivery",
    questions: [
      "How do I track my order?",
      "Why is my order delayed?",
      "What do order statuses mean?",
    ],
  },
  {
    title: "Restaurant Partners",
    description: "Support for restaurant registration and management.",
    icon: Store,
    color: "restaurant",
    questions: [
      "How do I register my restaurant?",
      "How do I add food items?",
      "How does email verification work?",
    ],
  },
  {
    title: "Feedback & Issues",
    description: "Tell us about your experience or report an issue.",
    icon: MessageCircle,
    color: "feedback",
    questions: [
      "How do I submit feedback?",
      "How can I report a problem?",
      "How can I contact support?",
    ],
  },
];

function HelpSupport() {
  const [search, setSearch] = useState("");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [subject, setSubject] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState("");
  const [error, setError] = useState("");

  const filteredTopics = helpTopics.filter((topic) => {
    const value = search.toLowerCase().trim();

    return (
      !value ||
      topic.title.toLowerCase().includes(value) ||
      topic.description.toLowerCase().includes(value) ||
      topic.questions.some((question) =>
        question.toLowerCase().includes(value)
      )
    );
  });

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError("");
    setSuccess("");

    if (!name.trim() || !email.trim() || !subject.trim() || !message.trim()) {
      setError("Please fill in all fields.");
      return;
    }

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError("Please enter a valid email address.");
      return;
    }

    try {
      setLoading(true);

      const response = await axios.post(`${API_URL}/api/support`, {
        name: name.trim(),
        email: email.trim().toLowerCase(),
        subject: subject.trim(),
        message: message.trim(),
      });

      setSuccess(
        response.data?.message ||
          "Your support request was submitted successfully."
      );

      setName("");
      setEmail("");
      setSubject("");
      setMessage("");
    } catch (err: unknown) {
      console.error("Support request error:", err);

      if (axios.isAxiosError(err)) {
        setError(
          typeof err.response?.data?.detail === "string"
            ? err.response.data.detail
            : "Unable to submit your request. Please try again or contact us directly."
        );
      } else {
        setError("Unable to connect to the server.");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="help-page">
      {/* HERO */}
      <section className="help-hero">
        <div className="help-hero-inner">
          <div className="help-hero-content">
            <span className="help-eyebrow">
              <Headphones size={15} />
              SMART FOODCOURT CARE
            </span>

            <h1>
              We're Here
              <br />
              <span>To Help You.</span>
            </h1>

            <p>
              Questions about your food, orders or account? Find quick
              answers or connect with our friendly support team.
            </p>

            <div className="help-search">
              <Search size={20} />
              <input
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="What can we help you find?"
                aria-label="Search help topics"
              />
              {search && (
                <button
                  type="button"
                  onClick={() => setSearch("")}
                  aria-label="Clear search"
                >
                  ×
                </button>
              )}
            </div>

            <div className="help-hero-note">
              <span><ShieldCheck size={16} /> Friendly support</span>
              <span><Clock size={16} /> Here when you need us</span>
            </div>
          </div>

          <div className="help-hero-visual">
            <div className="help-visual-card">
              <div className="help-visual-icon">
                <Headphones size={42} />
              </div>
              <span className="help-visual-label">SUPPORT CENTER</span>
              <h2>Need a hand?</h2>
              <p>
                We're just a message away. Let us make your experience
                better.
              </p>
              <div className="help-visual-footer">
                <span className="help-online-dot" />
                Always happy to help
              </div>
            </div>
            <div className="help-float-icon help-float-one">
              <MessageCircle size={22} />
            </div>
            <div className="help-float-icon help-float-two">
              <CircleHelp size={24} />
            </div>
          </div>
        </div>
      </section>

      {/* HELP TOPICS */}
      <section className="help-content">
        <div className="help-heading">
          <span>EXPLORE SUPPORT</span>
          <h2>How can we make things easier?</h2>
          <p>
            Choose a topic below and find answers to your most common
            questions.
          </p>
        </div>

        <div className="help-topic-grid">
          {filteredTopics.map((topic) => {
            const Icon = topic.icon;

            return (
              <article
                className={`help-topic-card help-${topic.color}`}
                key={topic.title}
              >
                <div className="help-topic-top">
                  <div className="help-topic-icon">
                    <Icon size={25} />
                  </div>
                  <ArrowRight size={19} className="help-topic-arrow" />
                </div>

                <h3>{topic.title}</h3>
                <p>{topic.description}</p>

                <ul>
                  {topic.questions.map((question) => (
                    <li key={question}>
                      <CircleHelp size={15} />
                      <span>{question}</span>
                    </li>
                  ))}
                </ul>

                <Link to="/faq" className="help-topic-link">
                  Explore FAQs <ArrowRight size={16} />
                </Link>
              </article>
            );
          })}
        </div>

        {filteredTopics.length === 0 && (
          <div className="help-no-results">
            <Search size={35} />
            <h3>No matching topics found</h3>
            <p>Try another keyword or browse all our support topics.</p>
            <button type="button" onClick={() => setSearch("")}>
              View all topics
            </button>
          </div>
        )}

       
      </section>
    </main>
  );
}

export default HelpSupport;
