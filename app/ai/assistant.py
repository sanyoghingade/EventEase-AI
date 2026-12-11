import json
import re
from app.ai.llm_client import generate_llm_response
from app.extensions import db
from app.models import AIConversation, Event, EventCategory, User
from app.utils.validators import ServiceError, validate_non_empty_string


def _log_conversation(
    user_id: int | None,
    session_type: str,
    prompt: str,
    response: str,
    provider_used: str,
    is_demo_mode: bool,
    sources: list | None = None,
) -> None:
    record = AIConversation(
        user_id=user_id,
        session_type=session_type,
        prompt=prompt[:4000],
        response=response[:8000],
        sources_json=json.dumps(sources or []),
        provider_used=provider_used[:40],
        is_demo_mode=is_demo_mode,
    )
    db.session.add(record)
    db.session.commit()


def suggest_tags_and_category(title: str, description: str = "") -> dict:
    """Infer relevant tags and match the closest existing EventCategory."""
    clean_title = validate_non_empty_string(title, "Event title", max_len=180)
    combined = f"{clean_title} {description}".lower()

    keyword_tags = {
        "ai": "AI",
        "llm": "LLM",
        "rag": "RAG",
        "machine learning": "Machine Learning",
        "python": "Python",
        "flask": "Flask",
        "hackathon": "Hackathon",
        "docker": "Docker",
        "cloud": "Cloud",
        "n8n": "n8n",
        "mcp": "MCP",
        "openclaw": "OpenClaw",
        "automation": "Automation",
        "placement": "Career",
        "interview": "Interview Prep",
        "workshop": "Workshop",
        "bootcamp": "Bootcamp",
    }
    tags = [label for kw, label in keyword_tags.items() if kw in combined]
    if not tags:
        words = [w.capitalize() for w in re.findall(r"[a-zA-Z]{4,}", clean_title)[:4]]
        tags = words or ["Campus Event", "Technical"]

    categories = EventCategory.query.all()
    best_cat = None
    best_score = -1
    for cat in categories:
        cat_tokens = set(re.findall(r"[a-z0-9]+", f"{cat.name} {cat.description}".lower()))
        text_tokens = set(re.findall(r"[a-z0-9]+", combined))
        overlap = len(cat_tokens & text_tokens)
        if overlap > best_score:
            best_score = overlap
            best_cat = cat

    return {
        "suggested_tags": tags[:6],
        "suggested_category": best_cat.to_dict() if best_cat else None,
    }


def generate_event_description(data: dict, user: User | None = None) -> dict:
    """Generate a structured event description, tags, and category suggestion."""
    title = validate_non_empty_string(data.get("title"), "Event title", max_len=180)
    category = str(data.get("category") or "").strip()
    location = str(data.get("location") or "JDCOEM Campus, Nagpur").strip()
    audience = str(data.get("audience") or "Engineering Students").strip()
    highlights = str(data.get("highlights") or "").strip()

    fallback_desc = (
        f"Join us for '{title}' at {location}, tailored specifically for {audience}. "
        f"{'Key focus areas include: ' + highlights + '. ' if highlights else ''}"
        "Participants will gain practical exposure through guided demonstrations, interactive Q&A, "
        "and collaborative problem-solving aligned with JD CAP Winter School 2026 standards. "
        "Limited seats are available—register early via EventPulse AI to confirm your spot."
    )

    system_prompt = (
        "You are an expert technical event organizer for an engineering college. "
        "Write a clear, engaging, well-structured 2-paragraph event description (100-160 words). "
        "Include learning outcomes and a call to register."
    )
    user_prompt = (
        f"Event Title: {title}\n"
        f"Category: {category or 'General Tech'}\n"
        f"Location: {location}\n"
        f"Target Audience: {audience}\n"
        f"Additional Highlights: {highlights or 'Hands-on session & Q&A'}"
    )

    llm_res = generate_llm_response(system_prompt, user_prompt, fallback_desc)
    suggestions = suggest_tags_and_category(title, f"{category} {highlights} {llm_res.text}")

    _log_conversation(
        user_id=user.id if user else None,
        session_type="description",
        prompt=user_prompt,
        response=llm_res.text,
        provider_used=llm_res.provider_used,
        is_demo_mode=llm_res.is_demo_mode,
    )

    return {
        "description": llm_res.text,
        "suggested_tags": suggestions["suggested_tags"],
        "suggested_category": suggestions["suggested_category"],
        "provider_used": llm_res.provider_used,
        "is_demo_mode": llm_res.is_demo_mode,
        "notice": llm_res.notice,
    }


def recommend_events_for_user(interests_raw: str | list | None, user: User | None = None, top_k: int = 4) -> dict:
    """Rank upcoming events by TF-IDF cosine similarity against user interests."""
    if isinstance(interests_raw, list):
        interest_text = ", ".join(str(x).strip() for x in interests_raw if str(x).strip())
    else:
        interest_text = str(interests_raw or "").strip()

    if not interest_text and user and user.interests:
        interest_text = user.interests

    if not interest_text:
        raise ServiceError("Please provide interests (or save them in your profile) for recommendations.", 400)

    upcoming_events = Event.query.filter(Event.status.in_(["upcoming", "ongoing"])).all()
    if not upcoming_events:
        return {
            "recommendations": [],
            "provider_used": "tfidf-matcher",
            "is_demo_mode": True,
            "notice": "No upcoming events available to recommend.",
        }

    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    corpus = [interest_text] + [
        f"{ev.title} {ev.description} {ev.tags} {ev.category.name if ev.category else ''}"
        for ev in upcoming_events
    ]
    vectorizer = TfidfVectorizer(stop_words="english")
    matrix = vectorizer.fit_transform(corpus)
    sims = cosine_similarity(matrix[0:1], matrix[1:]).flatten()

    scored = sorted(
        zip(upcoming_events, sims),
        key=lambda pair: (float(pair[1]), -pair[0].available_seats),
        reverse=True,
    )[:top_k]

    recommendations = []
    interest_tokens = {t.lower() for t in re.findall(r"[a-zA-Z0-9+#]+", interest_text)}
    for ev, score in scored:
        ev_text = f"{ev.title} {ev.tags} {ev.category.name if ev.category else ''}".lower()
        matched_terms = [tok for tok in interest_tokens if tok in ev_text]
        reason = (
            f"Matches your interest(s): {', '.join(matched_terms)}"
            if matched_terms
            else f"Recommended upcoming {ev.category.name if ev.category else 'campus'} event with {ev.available_seats} seats open."
        )
        recommendations.append(
            {
                "event": ev.to_dict(),
                "match_score": round(float(score), 3),
                "reason": reason,
            }
        )

    # Optionally refine top summary with LLM when live API key is configured
    summary_fallback = f"Top {len(recommendations)} events matched for interests: {interest_text}"
    summary_prompt = (
        f"User interests: {interest_text}\n"
        f"Matched events: {[r['event']['title'] for r in recommendations]}\n"
        "Give a concise 2-sentence recommendation overview."
    )
    llm_res = generate_llm_response(
        "You are an academic event advisor.",
        summary_prompt,
        summary_fallback,
    )

    _log_conversation(
        user_id=user.id if user else None,
        session_type="recommendation",
        prompt=interest_text,
        response=llm_res.text,
        provider_used=llm_res.provider_used,
        is_demo_mode=llm_res.is_demo_mode,
    )

    return {
        "summary": llm_res.text,
        "recommendations": recommendations,
        "provider_used": llm_res.provider_used,
        "is_demo_mode": llm_res.is_demo_mode,
        "notice": llm_res.notice,
    }


def answer_assistant_question(question: str, user: User | None = None) -> dict:
    """Answer general event queries and planning questions grounded on live DB events."""
    clean_q = validate_non_empty_string(question, "Question", max_len=1500)
    events = Event.query.order_by(Event.event_date.asc()).limit(12).all()

    events_context = "\n".join(
        f"- [ID {e.id}] {e.title} ({e.status}) on {e.event_date} at {e.start_time.strftime('%H:%M')} "
        f"| Venue: {e.location} | Seats left: {e.available_seats}/{e.capacity} | Tags: {e.tags}"
        for e in events
    ) or "No events currently scheduled."

    fallback = (
        f"[Demo Mode — Live Database Summary]\n"
        f"Regarding your question: \"{clean_q}\"\n\n"
        f"Here are the current events in the system:\n{events_context}\n\n"
        "Tip: Configure GEMINI_API_KEY, GROQ_API_KEY, OPENAI_API_KEY, or Ollama in .env for full conversational LLM answers."
    )

    system_prompt = (
        "You are the EventPulse AI Planning & Campus Assistant for JD College of Engineering and Management, Nagpur. "
        "Answer accurately using the live event catalog below. If planning an event, give practical actionable steps."
    )
    user_prompt = f"Live Events Catalog:\n{events_context}\n\nUser Question: {clean_q}"

    llm_res = generate_llm_response(system_prompt, user_prompt, fallback)
    _log_conversation(
        user_id=user.id if user else None,
        session_type="assistant",
        prompt=clean_q,
        response=llm_res.text,
        provider_used=llm_res.provider_used,
        is_demo_mode=llm_res.is_demo_mode,
    )

    return {
        "answer": llm_res.text,
        "provider_used": llm_res.provider_used,
        "is_demo_mode": llm_res.is_demo_mode,
        "notice": llm_res.notice,
    }
