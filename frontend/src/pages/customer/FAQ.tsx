import React, { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  Search,
  ChevronDown,
  HelpCircle,
  ShoppingBag,
  CreditCard,
  Truck,
  UserRound,
  Store,
  MessageCircle,
  ArrowRight,
  X,
} from "lucide-react";
import "./FAQ.css";

type FAQItem = {
  question: string;
  answer: string;
};

type FAQCategory = {
  name: string;
  icon: React.ElementType;
  questions: FAQItem[];
};

const faqCategories: FAQCategory[] = [
  {
    name: "General",
    icon: HelpCircle,
    questions: [
      {
        question: "What is Smart FoodCourt?",
        answer:
          "Smart FoodCourt is an online food ordering platform where customers can explore restaurants, browse food menus, place orders and track their orders.",
      },
      {
        question: "How do I use Smart FoodCourt?",
        answer:
          "Create a customer account, log in, browse available restaurants, select your favourite food items, add them to your cart and proceed to checkout.",
      },
      {
        question: "Is registration required to place an order?",
        answer:
          "Yes. You need a customer account to access the ordering and order management features.",
      },
    ],
  },
  {
    name: "Account & Registration",
    icon: UserRound,
    questions: [
      {
        question: "How do I create a customer account?",
        answer:
          "Open the Register page, select Customer, enter your details, create a password and complete the email OTP verification if requested.",
      },
      {
        question: "How do I verify my email?",
        answer:
          "After registration, check your registered email for the verification code. Enter the OTP on the verification page to complete the process.",
      },
      {
        question: "Why is CAPTCHA required?",
        answer:
          "CAPTCHA is a security verification step designed to help protect registration and login forms from automated submissions.",
      },
      {
        question: "What should I do if I cannot log in?",
        answer:
          "Check your email and password, ensure you selected the correct account type and try again. You can also use the Forgot Password option if available.",
      },
    ],
  },
  {
    name: "Food & Orders",
    icon: ShoppingBag,
    questions: [
      {
        question: "How can I browse restaurants?",
        answer:
          "Open the restaurant browsing section to explore available restaurants and their food menus.",
      },
      {
        question: "How do I add food to my cart?",
        answer:
          "Choose a restaurant, browse its menu, select a food item and use the Add to Cart option. Review your cart before checkout.",
      },
      {
        question: "Can I customize my food order?",
        answer:
          "Customization options depend on the food item and the options provided by the restaurant.",
      },
      {
        question: "How can I view my previous orders?",
        answer:
          "Log in to your customer account and open the My Orders section to view your order history and available order details.",
      },
      {
        question: "Can I cancel an order?",
        answer:
          "Order cancellation depends on the current order status and the cancellation options provided by the platform.",
      },
    ],
  },
  {
    name: "Payments",
    icon: CreditCard,
    questions: [
      {
        question: "Which payment methods are available?",
        answer:
          "Smart FoodCourt supports Cash on Delivery (COD), UPI and Debit Card options as configured at checkout.",
      },
      {
        question: "Can I check my payment details?",
        answer:
          "Check your order details and checkout information for the payment method and payment status available for your order.",
      },
      {
        question: "What should I do if my payment fails?",
        answer:
          "Check your payment status before trying again. If money was deducted but the order was not confirmed, contact support with your order details.",
      },
    ],
  },
  {
    name: "Delivery & Tracking",
    icon: Truck,
    questions: [
      {
        question: "How can I track my order?",
        answer:
          "Open My Orders and select the relevant order to view its available tracking information and current status.",
      },
      {
        question: "What do the order statuses mean?",
        answer:
          "Your order can move through statuses such as Placed, Accepted, Preparing, Ready and Completed. A restaurant may also reject an order.",
      },
      {
        question: "What should I do if my order is delayed?",
        answer:
          "Check the latest order status first. If you need more information, contact the restaurant or Smart FoodCourt support.",
      },
      {
        question: "Can I choose a delivery type?",
        answer:
          "Available order types include Delivery, Dine In and Take Away, depending on the options provided during checkout.",
      },
    ],
  },
  {
    name: "Restaurant Partners",
    icon: Store,
    questions: [
      {
        question: "How can I register my restaurant?",
        answer:
          "Open the Register page, select Restaurant, complete the restaurant and owner details, choose a dashboard theme and submit the registration form.",
      },
      {
        question: "Is email verification required for restaurants?",
        answer:
          "Restaurant registration uses email OTP verification. Complete the verification process to proceed with your restaurant account.",
      },
      {
        question: "How can I add food to my restaurant menu?",
        answer:
          "Log in through your restaurant account and open the food management section of your restaurant dashboard to manage menu items.",
      },
      {
        question: "Can I customize my restaurant dashboard?",
        answer:
          "Restaurant registration provides dashboard theme choices. The selected theme is intended to be applied to your restaurant dashboard.",
      },
    ],
  },
  {
    name: "Feedback & Support",
    icon: MessageCircle,
    questions: [
      {
        question: "How can I submit feedback?",
        answer:
          "Open the Feedback section and submit your rating and comments for an eligible completed or delivered order.",
      },
      {
        question: "How can I contact Smart FoodCourt?",
        answer:
          "Visit the Contact Us page to find the available contact details and send your query.",
      },
      {
        question: "What information should I provide when reporting a problem?",
        answer:
          "Include your registered email, relevant order details and a clear description of the issue. Do not share your password or OTP.",
      },
    ],
  },
];

function FAQ() {
  const [activeCategory, setActiveCategory] = useState("All");
  const [search, setSearch] = useState("");
  const [openQuestion, setOpenQuestion] = useState<string | null>(null);

  const categories = ["All", ...faqCategories.map((item) => item.name)];

  const filteredQuestions = useMemo(() => {
    return faqCategories
      .filter(
        (category) =>
          activeCategory === "All" || category.name === activeCategory
      )
      .map((category) => ({
        ...category,
        questions: category.questions.filter((item) => {
          const query = search.trim().toLowerCase();
          return (
            !query ||
            item.question.toLowerCase().includes(query) ||
            item.answer.toLowerCase().includes(query)
          );
        }),
      }))
      .filter((category) => category.questions.length > 0);
  }, [activeCategory, search]);

  const totalQuestions = faqCategories.reduce(
    (total, category) => total + category.questions.length,
    0
  );

  const handleCategoryChange = (category: string) => {
    setActiveCategory(category);
    setOpenQuestion(null);
  };

  return (
    <main className="faq-page">
      <section className="faq-hero">
        <div className="faq-hero-content">
          <span className="faq-eyebrow">SMART FOODCOURT SUPPORT</span>
          <h1>Frequently Asked Questions</h1>
          <p>
            Have questions? Find quick answers about accounts, food orders,
            payments, delivery and more.
          </p>

          <div className="faq-search">
            <Search size={21} />
            <input
              type="text"
              placeholder="Search for questions..."
              value={search}
              onChange={(event) => {
                setSearch(event.target.value);
                setOpenQuestion(null);
              }}
              aria-label="Search frequently asked questions"
            />
            {search && (
              <button
                type="button"
                onClick={() => setSearch("")}
                aria-label="Clear search"
              >
                <X size={19} />
              </button>
            )}
          </div>

          <span className="faq-count">
            Explore {totalQuestions} helpful answers
          </span>
        </div>

        <div className="faq-hero-decoration">
          <div className="faq-decoration-circle">
            <HelpCircle size={86} strokeWidth={1.3} />
          </div>
          <span className="faq-decoration-dot dot-one" />
          <span className="faq-decoration-dot dot-two" />
          <span className="faq-decoration-dot dot-three" />
        </div>
      </section>

      <section className="faq-main">
        <div className="faq-section-heading">
          <span>HELP CENTER</span>
          <h2>How can we help you?</h2>
          <p>Choose a category or search for your question.</p>
        </div>

        <div className="faq-category-list">
          {categories.map((category) => {
            const categoryData = faqCategories.find(
              (item) => item.name === category
            );
            const Icon = categoryData?.icon ?? HelpCircle;

            return (
              <button
                type="button"
                key={category}
                className={`faq-category-button ${
                  activeCategory === category ? "active" : ""
                }`}
                onClick={() => handleCategoryChange(category)}
              >
                {category === "All" ? (
                  <HelpCircle size={17} />
                ) : (
                  <Icon size={17} />
                )}
                {category}
              </button>
            );
          })}
        </div>

        <div className="faq-results">
          {filteredQuestions.length > 0 ? (
            filteredQuestions.map((category) => (
              <section className="faq-category-section" key={category.name}>
                <div className="faq-category-heading">
                  <category.icon size={21} />
                  <h3>{category.name}</h3>
                  <span>{category.questions.length} questions</span>
                </div>

                <div className="faq-accordion">
                  {category.questions.map((item, index) => {
                    const questionId = `${category.name}-${index}`;
                    const isOpen = openQuestion === questionId;

                    return (
                      <article
                        className={`faq-item ${isOpen ? "open" : ""}`}
                        key={questionId}
                      >
                        <button
                          type="button"
                          className="faq-question"
                          aria-expanded={isOpen}
                          onClick={() =>
                            setOpenQuestion(isOpen ? null : questionId)
                          }
                        >
                          <span>{item.question}</span>
                          <ChevronDown
                            size={20}
                            className="faq-chevron"
                          />
                        </button>

                        {isOpen && (
                          <div className="faq-answer">
                            <p>{item.answer}</p>
                          </div>
                        )}
                      </article>
                    );
                  })}
                </div>
              </section>
            ))
          ) : (
            <div className="faq-empty">
              <Search size={42} />
              <h3>No matching questions found</h3>
              <p>
                Try another search term or choose a different category.
              </p>
              <button
                type="button"
                onClick={() => {
                  setSearch("");
                  setActiveCategory("All");
                }}
              >
                Clear Filters
              </button>
            </div>
          )}
        </div>
      </section>

      <section className="faq-contact-section">
        <div className="faq-contact-icon">
          <MessageCircle size={30} />
        </div>
        <div className="faq-contact-copy">
          <h2>Still have questions?</h2>
          <p>
            Our support team is here to help you with your Smart FoodCourt
            experience.
          </p>
        </div>
        <Link to="/contact" className="faq-contact-button">
          Contact Support <ArrowRight size={18} />
        </Link>
      </section>
    </main>
  );
}

export default FAQ;