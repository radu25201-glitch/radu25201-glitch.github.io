import requests
import streamlit as st
from datetime import datetime
import json
from deep_translator import GoogleTranslator


GROQ_API_KEY = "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"
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "llama-3.1-8b-instant"

NEWSAPI_KEY = "eff88282570c4e888ebe5988adf7071b"
NEWSDATA_KEY = "pub_4588083ba9e6452b9ec9b75278eac34d"
GNEWS_KEY = "492d135095add849d23512f3ae1caa1c"

NEWSAPI_URL = "https://newsapi.org/v2/everything"
NEWSDATA_BASE_URL = "https://newsdata.io/api/1"
GNEWS_URL = "https://gnews.io/api/v4/search"

LANGUAGES = {
    "English":    {"newsapi": "en", "newsdata": "en", "gnews": "en"},
    "Romanian":   {"newsapi": "ro", "newsdata": "ro", "gnews": "ro"},
    "French":     {"newsapi": "fr", "newsdata": "fr", "gnews": "fr"},
    "Spanish":    {"newsapi": "es", "newsdata": "es", "gnews": "es"},
    "German":     {"newsapi": "de", "newsdata": "de", "gnews": "de"},
    "Italian":    {"newsapi": "it", "newsdata": "it", "gnews": "it"},
    "Portuguese": {"newsapi": "pt", "newsdata": "pt", "gnews": "pt"},
    "Dutch":      {"newsapi": "nl", "newsdata": "nl", "gnews": "nl"},
    "Russian":    {"newsapi": "ru", "newsdata": "ru", "gnews": "ru"},
    "Hungarian":  {"newsapi": "hu", "newsdata": "hu", "gnews": "hu"},
    "Polish":     {"newsapi": "pl", "newsdata": "pl", "gnews": "pl"},
    "Greek":      {"newsapi": "el", "newsdata": "el", "gnews": "el"},
}

ALL_LANGUAGE_CODES = {
    "newsapi":  ["en", "ro", "fr", "es", "de", "it", "pt", "nl", "ru", "hu", "pl", "el"],
    "newsdata": ["en", "ro", "fr", "es", "de", "it", "pt", "nl", "ru", "hu", "pl", "el"],
    "gnews":    ["en", "ro", "fr", "es", "de", "it", "pt", "nl", "ru", "hu", "pl", "el"],
}

TRANSLATE_TARGET_LANGS = ["en", "fr", "es", "de", "it", "nl", "ru", "hu", "pl", "el", "pt"]

SORT_OPTIONS = {
    "Data publicării (cel mai nou)": "publishedAt",
    "Relevanță": "relevancy",
    "Popularitate": "popularity",
}

GNEWS_SORT_OPTIONS = {
    "publishedAt": "publishedAt",
    "relevancy":   "relevance",
    "popularity":  "publishedAt",
}

SEARCH_IN_OPTIONS = {
    "Titlu, descriere și conținut": "title,description,content",
    "Doar titlu":                   "title",
    "Doar descriere":               "description",
    "Doar conținut":                "content",
    "Titlu și descriere":           "title,description",
}

NEWSDATA_ENDPOINTS = {
    "Latest — ultimele 48h (întârziere 12h)": "/latest",
    "Archive — orice perioadă":               "/news",
}

NEWS_SOURCES = ["NewsAPI.org", "NewsData.io", "GNews", "Toate"]
MODES = ["🔍 Căutare standard", "🤖 Analiză AI — cele mai importante știri"]


# ── Traducere automată ───────────────────────────────────────────────────────

@st.cache_data(show_spinner=False)
def expand_topic_multilang(topic: str) -> str:
    """
    Traduce topic-ul în toate limbile țintă folosind Google Translate (gratuit,
    fără cheie API) și construiește un query OR pentru API-urile de știri.
    Rezultatul este cache-uit per topic, deci traducerea se face o singură dată.
    """
    translations = {topic.strip()}

    for lang in TRANSLATE_TARGET_LANGS:
        try:
            translated = GoogleTranslator(source="auto", target=lang).translate(topic.strip())
            if translated and translated.strip().lower() != topic.strip().lower():
                translations.add(translated.strip())
        except Exception:
            pass  # dacă o limbă eșuează, continuăm cu restul

    parts = [f'"{t}"' for t in translations]
    return " OR ".join(parts)


# ── Utilitare ────────────────────────────────────────────────────────────────

def quote_query(topic):
    topic = topic.strip()
    if topic.startswith('"') and topic.endswith('"'):
        return topic
    special_chars = ["-", "+", "/", ":", "(", ")", "&"]
    if any(c in topic for c in special_chars):
        return f'"{topic}"'
    return topic


def deduplicate(articles):
    seen_urls   = set()
    seen_titles = set()
    unique = []
    for a in articles:
        url   = a.get("url",   "").strip().rstrip("/")
        title = a.get("title", "").strip().lower()[:80]
        if url in seen_urls or title in seen_titles:
            continue
        seen_urls.add(url)
        if title:
            seen_titles.add(title)
        unique.append(a)
    return unique


# ── Fetch funcții ────────────────────────────────────────────────────────────

def fetch_newsapi(topic, language="en", page_size=20, from_date=None, to_date=None,
                  sort_by="publishedAt", domains=None, exclude_domains=None, search_in=None):
    params = {
        "q":        topic,
        "apiKey":   NEWSAPI_KEY,
        "pageSize": page_size,
        "sortBy":   sort_by,
        "language": language,
    }
    if from_date:       params["from"]           = from_date
    if to_date:         params["to"]             = to_date
    if domains:         params["domains"]        = domains
    if exclude_domains: params["excludeDomains"] = exclude_domains
    if search_in:       params["searchIn"]       = search_in

    try:
        response = requests.get(NEWSAPI_URL, params=params, timeout=10)
        if response.status_code == 200:
            articles = response.json().get("articles", [])
            return [
                {
                    "title":       a.get("title", ""),
                    "description": a.get("description", ""),
                    "url":         a.get("url", ""),
                    "publishedAt": a.get("publishedAt", ""),
                    "source":      a.get("source", {}).get("name", "NewsAPI"),
                    "_source_api": "NewsAPI.org",
                }
                for a in articles
            ]
        else:
            st.warning(f"NewsAPI eroare {response.status_code}: {response.json().get('message', '')}")
            return []
    except Exception as e:
        st.warning(f"NewsAPI indisponibil: {e}")
        return []


def fetch_newsdata(topic, language="en", page_size=10, from_date=None, to_date=None,
                   endpoint="/latest"):
    url = NEWSDATA_BASE_URL + endpoint
    params = {
        "q":        topic,
        "apikey":   NEWSDATA_KEY,
        "language": language,
        "size":     min(page_size, 10),
    }
    if endpoint == "/news":
        if from_date: params["from_date"] = f"{from_date} 00:00:00"
        if to_date:   params["to_date"]   = f"{to_date} 23:59:59"

    try:
        response = requests.get(url, params=params, timeout=10)
        if response.status_code == 200:
            articles = response.json().get("results", [])
            return [
                {
                    "title":       a.get("title", ""),
                    "description": a.get("description", "") or a.get("content", ""),
                    "url":         a.get("link", ""),
                    "publishedAt": (a.get("pubDate", "") or "").replace(" ", "T") + "Z",
                    "source":      a.get("source_id", "NewsData"),
                    "_source_api": f"NewsData.io ({endpoint})",
                }
                for a in articles
            ]
        else:
            st.warning(f"NewsData eroare {response.status_code}: {response.json().get('message', '')}")
            return []
    except Exception as e:
        st.warning(f"NewsData indisponibil: {e}")
        return []


def fetch_gnews(topic, language="en", page_size=10, from_date=None, to_date=None,
                sort_by="publishedAt"):
    params = {
        "q":      topic,
        "token":  GNEWS_KEY,
        "lang":   language,
        "max":    min(page_size, 10),
        "sortby": GNEWS_SORT_OPTIONS.get(sort_by, "publishedAt"),
    }
    if from_date: params["from"] = f"{from_date}T00:00:00Z"
    if to_date:   params["to"]   = f"{to_date}T23:59:59Z"

    try:
        response = requests.get(GNEWS_URL, params=params, timeout=10)
        if response.status_code == 200:
            articles = response.json().get("articles", [])
            return [
                {
                    "title":       a.get("title", ""),
                    "description": a.get("description", ""),
                    "url":         a.get("url", ""),
                    "publishedAt": a.get("publishedAt", ""),
                    "source":      a.get("source", {}).get("name", "GNews"),
                    "_source_api": "GNews",
                }
                for a in articles
            ]
        else:
            st.warning(f"GNews eroare {response.status_code}: {response.json().get('errors', '')}")
            return []
    except Exception as e:
        st.warning(f"GNews indisponibil: {e}")
        return []


def fetch_all_languages(topic_expanded, topic_simple, page_size, from_date, to_date, sort_by,
                        selected_source, newsdata_endpoint, domains, exclude_domains, search_in):
    """Colectează știri din toate limbile disponibile pentru modul AI.
    - topic_expanded : query OR multilingv (NewsAPI + GNews suportă această sintaxă)
    - topic_simple   : termenul original simplu (NewsData nu suportă sintaxa OR cu ghilimele)
    """
    all_articles = []
    for lang_code in ALL_LANGUAGE_CODES["newsapi"]:
        if selected_source in ("NewsAPI.org", "Toate"):
            all_articles.extend(fetch_newsapi(
                topic_expanded, language=lang_code, page_size=page_size,
                from_date=from_date, to_date=to_date, sort_by=sort_by,
                domains=domains or None, exclude_domains=exclude_domains or None,
                search_in=search_in,
            ))
        if selected_source in ("NewsData.io", "Toate"):
            all_articles.extend(fetch_newsdata(
                topic_simple, language=lang_code, page_size=page_size,
                from_date=from_date, to_date=to_date, endpoint=newsdata_endpoint,
            ))
        if selected_source in ("GNews", "Toate"):
            all_articles.extend(fetch_gnews(
                topic_expanded, language=lang_code, page_size=page_size,
                from_date=from_date, to_date=to_date, sort_by=sort_by,
            ))
    return all_articles


# ── AI ───────────────────────────────────────────────────────────────────────

def build_articles_text(articles, max_articles=30, desc_len=100):
    """Construiește textul compact al articolelor pentru prompt."""
    result = []
    for i, a in enumerate(articles[:max_articles]):
        pub  = a.get("publishedAt", "")[:10]
        desc = (a.get("description", "") or "")[:desc_len].replace("\n", " ")
        title = a.get("title", "")
        source = a.get("source", "")
        result.append(f"[{i+1}] {title} | {source} | {pub} | {desc}")
    return "\n".join(result)


def call_groq(system_prompt, user_prompt):
    """Apel de bază către Groq API."""
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type":  "application/json",
    }
    payload = {
        "model": GROQ_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt},
        ],
        "temperature":     0.3,
        "max_tokens":      2000,
        "response_format": {"type": "json_object"},
    }
    response = requests.post(GROQ_API_URL, headers=headers, json=payload, timeout=60)
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"].strip()


def parse_json_safe(raw):
    import re
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r'\{.*\}', raw, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except Exception:
                pass
    return None


def analyze_with_ai(topic, articles):
    """
    Analizează articolele cu Groq în batches de 30 dacă sunt prea multe,
    apoi face o sinteză finală din selecțiile intermediare.
    """
    BATCH = 30

    system_prompt = (
        "Ești un editor de știri expert, multilingual. "
        "Răspunzi DOAR cu JSON valid, fără text în afara JSON-ului, "
        "fără markdown, fără backtick-uri, fără explicații."
    )

    def make_prompt(articles_subset, n):
        text = build_articles_text(articles_subset, max_articles=n, desc_len=100)
        return (
            f'Ai {n} articole despre "{topic}". '
            "Selectează maxim 10 cele mai importante, elimină duplicatele. "
            "Răspunde STRICT JSON: "
            '{"summary": "rezumat 3-4 prop romana", '
            '"selected": [{"index": <1-based>, "importance": "<titlu scurt ro>", '
            '"rezumat_ro": "<2-3 prop ro>"}]}'
            f"\n\nArticole:\n{text}"
        )

    # ── un singur batch ──────────────────────────────────────────────────────
    if len(articles) <= BATCH:
        try:
            raw = call_groq(system_prompt, make_prompt(articles, min(len(articles), BATCH)))
            return parse_json_safe(raw), articles
        except Exception as e:
            st.error(f"Eroare Groq API: {e}")
            return None, articles

    # ── multiple batches ─────────────────────────────────────────────────────
    st.info(f"📦 {len(articles)} articole — procesez în batches de {BATCH}...")
    candidate_articles = []

    for batch_start in range(0, len(articles), BATCH):
        batch = articles[batch_start: batch_start + BATCH]
        try:
            raw = call_groq(system_prompt, make_prompt(batch, len(batch)))
            result = parse_json_safe(raw)
            if result:
                for item in result.get("selected", []):
                    gi = item.get("index", 1) - 1 + batch_start
                    if 0 <= gi < len(articles):
                        candidate_articles.append(articles[gi])
        except Exception as e:
            st.warning(f"Batch {batch_start // BATCH + 1} eșuat: {e}")

    if not candidate_articles:
        st.error("Niciun articol selectat din batches.")
        return None, articles

    # ── sinteză finală ───────────────────────────────────────────────────────
    st.info(f"🔄 Sintetizez {len(candidate_articles)} candidați finali...")
    try:
        raw = call_groq(system_prompt, make_prompt(candidate_articles, min(len(candidate_articles), BATCH)))
        return parse_json_safe(raw), candidate_articles
    except Exception as e:
        st.error(f"Eroare Groq API la sinteză finală: {e}")
        return None, candidate_articles



# ── Afișare ──────────────────────────────────────────────────────────────────

def display_articles(articles):
    for article in articles:
        st.subheader(article.get("title", "Fără titlu"))
        st.write(article.get("description") or "")
        published_at = article.get("publishedAt")
        if published_at:
            try:
                dt          = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
                source_name = article.get("source", "Sursă necunoscută")
                api_badge   = article.get("_source_api", "")
                st.caption(
                    f"🕒 {dt.strftime('%Y-%m-%d %H:%M:%S')} UTC  ·  "
                    f"📰 {source_name}  ·  🔌 {api_badge}"
                )
            except ValueError:
                pass
        st.markdown(f"[Citește mai mult]({article['url']})")
        st.markdown("---")


# ── Interfață Streamlit ──────────────────────────────────────────────────────

st.title("🌐 Personal AI News Aggregator")

# ── Mod de funcționare ───────────────────────────────────────────────────────
with st.expander("🎯 Mod de funcționare", expanded=True):
    selected_mode = st.radio("Alege modul:", MODES, horizontal=True)
    if selected_mode == MODES[1]:
        st.info(
            "🤖 Modul AI colectează știri din toate limbile disponibile, "
            "apoi Groq AI selectează și rezumă în română cele mai importante 10 știri."
        )

# ── Sursă API ────────────────────────────────────────────────────────────────
with st.expander("🔌 Sursă de știri", expanded=True):
    selected_source = st.radio("Folosește API-ul:", NEWS_SOURCES, horizontal=True)

    if selected_source in ("NewsData.io", "Toate"):
        newsdata_endpoint_label = st.selectbox(
            "Endpoint NewsData.io:",
            list(NEWSDATA_ENDPOINTS.keys()),
            help="Latest = știri din ultimele 48h (întârziere 12h). Archive = filtrare după dată.",
        )
        newsdata_endpoint = NEWSDATA_ENDPOINTS[newsdata_endpoint_label]
        if newsdata_endpoint == "/latest":
            st.info("ℹ️ Pe endpoint-ul Latest, filtrele de dată sunt ignorate de NewsData.io.")
    else:
        newsdata_endpoint = "/latest"

    if selected_source == "GNews":
        st.info("ℹ️ GNews: max 10 articole/limbă, 100 requests/zi pe planul gratuit.")
    if selected_source == "Toate":
        st.info("ℹ️ Se folosesc toate cele 3 API-uri simultan. Rezultatele sunt deduplicate automat.")

# ── Subiect și limbă ─────────────────────────────────────────────────────────
with st.expander("🔍 Subiect și limbă", expanded=True):
    topic = st.text_input(
        "Subiect:",
        "Artificial Intelligence",
        help='Scrie în orice limbă — traducerea multilingvă este automată. '
             'Pentru expresii exacte folosește ghilimele: "romania mare".',
    )

    if selected_mode == MODES[0]:
        selected_language_names = st.multiselect(
            "Limbă(i) preferate:",
            options=list(LANGUAGES.keys()),
            default=["English"],
        )
    else:
        st.info("🌍 Modul AI caută automat în toate limbile disponibile.")
        selected_language_names = list(LANGUAGES.keys())

# ── Filtre de căutare ────────────────────────────────────────────────────────
with st.expander("⚙️ Filtre de căutare", expanded=True):
    col1, col2 = st.columns(2)
    with col1:
        today      = datetime.utcnow().date()
        from_date  = st.date_input("Data de început:", today)
        sort_label = st.selectbox("Sortare după:", list(SORT_OPTIONS.keys()))
        sort_by    = SORT_OPTIONS[sort_label]
        domains    = st.text_input(
            "Domenii incluse (opțional):",
            placeholder="ex: bbc.co.uk, reuters.com",
            help="Doar pentru NewsAPI. Separat prin virgulă.",
        )
    with col2:
        to_date         = st.date_input("Data de sfârșit:", today)
        page_size       = st.number_input("Nr. articole / limbă:", min_value=1, max_value=100, value=20)
        exclude_domains = st.text_input(
            "Domenii excluse (opțional):",
            placeholder="ex: tabloid.com",
            help="Doar pentru NewsAPI. Separat prin virgulă.",
        )

# ── Căutare avansată ─────────────────────────────────────────────────────────
with st.expander("🔬 Căutare avansată", expanded=False):
    search_in_label = st.selectbox(
        "Caută în câmpurile:",
        list(SEARCH_IN_OPTIONS.keys()),
        help="Doar pentru NewsAPI.",
    )
    search_in = SEARCH_IN_OPTIONS[search_in_label]

# ── Fetch și afișare ─────────────────────────────────────────────────────────
if st.button("🔎 Caută știri"):
    if not topic:
        st.warning("Introdu un subiect de căutat.")
    else:
        if selected_mode == MODES[0] and not selected_language_names:
            st.info("🌍 Nu ai selectat nicio limbă, se caută în toate limbile disponibile.")
            selected_language_names = list(LANGUAGES.keys())

        # ── Traducere automată ────────────────────────────────────────────────
        with st.spinner("🌐 Traduc subiectul în toate limbile..."):
            topic_expanded = expand_topic_multilang(topic)

        n_translations = topic_expanded.count(" OR ") + 1
        if n_translations > 1:
            st.success(f"🌍 Subiect tradus automat în **{n_translations} variante lingvistice**.")
            with st.expander("🔎 Vezi toate traducerile folosite"):
                for part in topic_expanded.split(" OR "):
                    clean = part.strip('"')
                    st.write(f"• {clean}")

        all_articles = []

        # ── MOD STANDARD ─────────────────────────────────────────────────────
        if selected_mode == MODES[0]:
            st.write(f"Se caută știri despre **{topic}**...")
            for lang_name in selected_language_names:
                lang_codes = LANGUAGES[lang_name]

                if selected_source in ("NewsAPI.org", "Toate"):
                    all_articles.extend(fetch_newsapi(
                        topic_expanded,
                        language=lang_codes["newsapi"],
                        page_size=int(page_size),
                        from_date=from_date.isoformat(),
                        to_date=to_date.isoformat(),
                        sort_by=sort_by,
                        domains=domains.strip() or None,
                        exclude_domains=exclude_domains.strip() or None,
                        search_in=search_in,
                    ))
                if selected_source in ("NewsData.io", "Toate"):
                    all_articles.extend(fetch_newsdata(
                        topic,
                        language=lang_codes["newsdata"],
                        page_size=int(page_size),
                        from_date=from_date.isoformat(),
                        to_date=to_date.isoformat(),
                        endpoint=newsdata_endpoint,
                    ))
                if selected_source in ("GNews", "Toate"):
                    all_articles.extend(fetch_gnews(
                        topic_expanded,
                        language=lang_codes["gnews"],
                        page_size=int(page_size),
                        from_date=from_date.isoformat(),
                        to_date=to_date.isoformat(),
                        sort_by=sort_by,
                    ))

            all_articles = deduplicate(all_articles)
            if sort_by == "publishedAt":
                all_articles.sort(key=lambda x: x.get("publishedAt", ""), reverse=True)

            if all_articles:
                st.success(f"{len(all_articles)} articole unice găsite.")
                display_articles(all_articles)
            else:
                st.info("Nu s-au găsit articole pentru filtrele selectate.")

        # ── MOD AI ───────────────────────────────────────────────────────────
        else:
            with st.spinner("🌍 Colectez știri din toate limbile..."):
                all_articles = fetch_all_languages(
                    topic_expanded=topic_expanded,
                    topic_simple=topic,
                    page_size=5,
                    from_date=from_date.isoformat(),
                    to_date=to_date.isoformat(),
                    sort_by=sort_by,
                    selected_source=selected_source,
                    newsdata_endpoint=newsdata_endpoint,
                    domains=domains.strip(),
                    exclude_domains=exclude_domains.strip(),
                    search_in=search_in,
                )
                all_articles = deduplicate(all_articles)

            if not all_articles:
                st.info("Nu s-au găsit articole pentru filtrele selectate.")
            else:
                st.write(f"📥 {len(all_articles)} articole colectate. Se analizează cu AI...")

                with st.spinner("🤖 Groq AI analizează și selectează cele mai importante știri..."):
                    result, display_articles_pool = analyze_with_ai(topic, all_articles)

                if result:
                    st.markdown("## 📋 Rezumat general")
                    st.info(result.get("summary", ""))
                    st.markdown("---")

                    st.markdown("## 🏆 Cele mai importante 10 știri")
                    selected = result.get("selected", [])

                    for i, item in enumerate(selected):
                        idx = item.get("index", 1) - 1
                        if 0 <= idx < len(display_articles_pool):
                            article    = display_articles_pool[idx]
                            importance = item.get("importance", "")
                            rezumat    = item.get("rezumat_ro", "")

                            st.markdown(f"### {i+1}. {article.get('title', 'Fără titlu')}")
                            if importance:
                                st.markdown(f"**⭐ De ce e importantă:** {importance}")
                            if rezumat:
                                st.markdown(f"**📝 Rezumat:** {rezumat}")

                            published_at = article.get("publishedAt", "")
                            if published_at:
                                try:
                                    dt          = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
                                    source_name = article.get("source", "Sursă necunoscută")
                                    api_badge   = article.get("_source_api", "")
                                    st.caption(
                                        f"🕒 {dt.strftime('%Y-%m-%d %H:%M:%S')} UTC  ·  "
                                        f"📰 {source_name}  ·  🔌 {api_badge}"
                                    )
                                except ValueError:
                                    pass
                            st.markdown(f"[Citește articolul complet]({article['url']})")
                            st.markdown("---")
