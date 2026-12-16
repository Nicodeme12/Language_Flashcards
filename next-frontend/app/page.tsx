'use client';
import { useEffect, useState } from 'react';
import { supabase } from '../utils/supabase';

const LANGUAGES = [
  { code: 'rw', name: 'Kinyarwanda' },
  { code: 'en', name: 'English' },
  { code: 'fr', name: 'French' },
  { code: 'es', name: 'Spanish' },
  { code: 'sw', name: 'Swahili' },
  { code: 'pt', name: 'Portuguese' },
  { code: 'de', name: 'German' },
  { code: 'ar', name: 'Arabic' },
  { code: 'zh', name: 'Chinese' },
  { code: 'ja', name: 'Japanese' },
  { code: 'hi', name: 'Hindi' },
  { code: 'it', name: 'Italian' },
  { code: 'ko', name: 'Korean' },
  { code: 'ru', name: 'Russian' },
  { code: 'nl', name: 'Dutch' },
  { code: 'tr', name: 'Turkish' },
  { code: 'id', name: 'Indonesian' },
  { code: 'pl', name: 'Polish' },
];

const languageName = (code: string) =>
  LANGUAGES.find((language) => language.code === code)?.name ?? code;

const API_URL = (process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000/api').replace(/\/+$/, '');

const getAuthHeaders = async () => {
  const { data: { session } } = await supabase.auth.getSession();
  const token = session?.access_token;
  return {
    'Content-Type': 'application/json',
    ...(token && { 'Authorization': `Bearer ${token}` })
  };
};

export default function Home() {
  const [user, setUser] = useState<any>(null);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [authMode, setAuthMode] = useState<'login' | 'signup'>('signup');
  const [authMessage, setAuthMessage] = useState('');
  const [authError, setAuthError] = useState('');
  const [isAuthenticating, setIsAuthenticating] = useState(false);
  const [logoutError, setLogoutError] = useState('');
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  const [cards, setCards] = useState<any[]>([]);
  const [filteredCards, setFilteredCards] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [dueCount, setDueCount] = useState(0);
  
  const [front, setFront] = useState('');
  const [back, setBack] = useState('');
  const [deckId, setDeckId] = useState('1');
  const [sourceLanguage, setSourceLanguage] = useState('rw');
  const [targetLanguage, setTargetLanguage] = useState('en');
  const [isTranslating, setIsTranslating] = useState(false);
  const [translationError, setTranslationError] = useState('');
  const [backIsManuallyEdited, setBackIsManuallyEdited] = useState(false);
  const [currentCardIndex, setCurrentCardIndex] = useState(0);
  const [isFlipped, setIsFlipped] = useState(false);
  const [studyMode, setStudyMode] = useState<'all' | 'due'>('all');

  // --- HELP MODAL STATE ---
  const [isHelpOpen, setIsHelpOpen] = useState(false);
  const [helpMessage, setHelpMessage] = useState('');
  const [helpStatus, setHelpStatus] = useState<{ type: 'success' | 'error' | null, text: string }>({ type: null, text: '' });
  const [isSendingHelp, setIsSendingHelp] = useState(false);
  const [myMessages, setMyMessages] = useState<any[]>([]);

  useEffect(() => {
    supabase.auth.getSession().then(({ data: { session } }) => {
      setUser(session?.user ?? null);
    });
    const { data: { subscription } } = supabase.auth.onAuthStateChange((_event, session) => {
      setUser(session?.user ?? null);
    });
    return () => subscription.unsubscribe();
  }, []);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthError('');
    setAuthMessage('');
    setIsAuthenticating(true);
    try {
      const { error } = authMode === 'login'
        ? await supabase.auth.signInWithPassword({ email, password })
        : await supabase.auth.signUp({ email, password });

      if (error) {
        setAuthError(error.message);
      } else if (authMode === 'signup') {
        setAuthMessage('Account created. Check your email to confirm your address, then sign in.');
        setAuthMode('login');
      }
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : 'Unable to authenticate right now.');
    } finally {
      setIsAuthenticating(false);
    }
  };

  const handleLogout = async () => {
    setLogoutError('');
    setIsLoggingOut(true);
    try {
      const { error } = await supabase.auth.signOut();
      if (error) {
        setLogoutError(error.message);
      }
    } catch (error) {
      setLogoutError(error instanceof Error ? error.message : 'Unable to sign out right now.');
    } finally {
      setIsLoggingOut(false);
    }
  };

  const fetchCards = async () => {
    try {
      const res = await fetch(`${API_URL}/cards/`, { headers: await getAuthHeaders() });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.error || data.detail || `Failed to load flashcards (HTTP ${res.status}).`);
      }
      const cardArray = data.results ? data.results : data;
      if (Array.isArray(cardArray)) {
        setCards(cardArray);
        setFilteredCards(cardArray);
      } else {
        setCards([]);
        setFilteredCards([]);
      }
      setError('');
    } catch (err: any) {
      console.error("Fetch failed:", err);
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const fetchDueCards = async () => {
    try {
      const res = await fetch(`${API_URL}/cards/due/`, { headers: await getAuthHeaders() });
      const data = await res.json();
      setDueCount(data.count || 0);
      if (studyMode === 'due' && Array.isArray(data.cards)) {
        setFilteredCards(data.cards);
      }
    } catch (err) {
      console.log("Error fetching due cards", err);
    }
  };

  const fetchMyMessages = async () => {
    try {
      const res = await fetch(`${API_URL}/help/`, { headers: await getAuthHeaders() });
      const data = await res.json();
      if (Array.isArray(data)) {
        const myReqs = data.filter((req: any) => req.email === user?.email);
        setMyMessages(myReqs);
      }
    } catch (err) {
      console.log("Error fetching messages", err);
    }
  };

  useEffect(() => {
    if (user) {
      fetchCards();
      fetchDueCards();
    }
  }, [user]);

  useEffect(() => {
    if (!isHelpOpen || !user) return;

    fetchMyMessages();
    const interval = window.setInterval(fetchMyMessages, 5000);
    return () => window.clearInterval(interval);
  }, [isHelpOpen, user]);

  useEffect(() => {
    const text = front.trim();
    if (!user || !text || backIsManuallyEdited) return;

    const controller = new AbortController();
    let cancelled = false;
    const timeout = window.setTimeout(async () => {
      setIsTranslating(true);
      setTranslationError('');
      try {
        const res = await fetch(`${API_URL}/translate/`, {
          method: 'POST',
          headers: await getAuthHeaders(),
          body: JSON.stringify({
            text,
            source_language: sourceLanguage,
            target_language: targetLanguage,
          }),
          signal: controller.signal,
        });
        const data = await res.json();
        if (!res.ok) {
          throw new Error(data.error || 'Automatic translation failed.');
        }
        if (!cancelled) setBack(data.translation);
      } catch (err) {
        if (!cancelled && !controller.signal.aborted) {
          setBack('');
          setTranslationError(
            err instanceof Error
              ? err.message
              : 'Automatic translation is unavailable for this pair.'
          );
        }
      } finally {
        if (!cancelled) setIsTranslating(false);
      }
    }, 500);

    return () => {
      cancelled = true;
      window.clearTimeout(timeout);
      controller.abort();
    };
  }, [front, sourceLanguage, targetLanguage, user, backIsManuallyEdited]);

  useEffect(() => {
    if (studyMode === 'all') {
      setFilteredCards(cards);
    } else {
      fetchDueCards();
    }
  }, [studyMode, cards]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!front.trim()) return alert('Enter a word or phrase to study.');
    if (sourceLanguage === targetLanguage) {
      return alert('Choose two different languages.');
    }
    try {
      const res = await fetch(`${API_URL}/cards/`, {
        method: 'POST',
        headers: await getAuthHeaders(),
        body: JSON.stringify({
          front: front.trim(),
          back: back.trim(),
          deck: parseInt(deckId, 10),
          source_language: sourceLanguage,
          target_language: targetLanguage,
        }),
      });
      if (!res.ok) {
        const data = await res.json();
        throw new Error(data.error || 'Server rejected the card.');
      }
      setFront('');
      setBack('');
      setBackIsManuallyEdited(false);
      setTranslationError('');
      setIsTranslating(false);
      fetchCards();
      fetchDueCards();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const handleRate = async (result: 'correct' | 'wrong') => {
    if (filteredCards.length === 0) return;
    const currentCard = filteredCards[currentCardIndex] ?? filteredCards[0];
    try {
      const res = await fetch(`${API_URL}/cards/${currentCard.id}/rate/`, {
        method: 'POST',
        headers: await getAuthHeaders(),
        body: JSON.stringify({ result }),
      });
      if (!res.ok) throw new Error('Failed to save review');
      const data = await res.json();
      alert(`Saved! Next review date: ${data.next_review}`);
      setIsFlipped(false);
      setCurrentCardIndex((prev) => (prev < filteredCards.length - 1 ? prev + 1 : 0));
      fetchCards(); 
      fetchDueCards(); 
    } catch (err: any) {
      alert(err.message);
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm('Are you sure you want to delete this card?')) return;
    try {
      const res = await fetch(`${API_URL}/cards/${id}/`, {
        method: 'DELETE',
        headers: await getAuthHeaders(),
      });
      if (res.ok) {
        fetchCards();
        fetchDueCards();
      }
    } catch (err) {
      alert("Error deleting card");
    }
  };

  const handleSendHelp = async () => {
    const message = helpMessage.trim();
    if (!message) {
      setHelpStatus({ type: 'error', text: 'Please describe what you need help with.' });
      return;
    }
    if (message.length < 10) {
      setHelpStatus({ type: 'error', text: 'Please provide at least 10 characters so the tutor can understand the issue.' });
      return;
    }
    if (message.length > 2000) {
      setHelpStatus({ type: 'error', text: 'Please keep your message under 2000 characters.' });
      return;
    }
    setIsSendingHelp(true);
    setHelpStatus({ type: 'success', text: 'Sending your request...' });

    try {
      const res = await fetch(`${API_URL}/help/`, {
        method: 'POST',
        headers: await getAuthHeaders(),
        body: JSON.stringify({ message }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || 'Failed to send help request');

      setHelpStatus({
        type: 'success',
        text: data.reply
          ? `Request #${data.id} sent and answered. See the response below.`
          : data.message || `Request #${data.id} saved. The support team can follow up here.`,
      });
      setMyMessages((messages) => [
        {
          id: data.id,
          email: user?.email,
          message,
          status: data.status,
          reply: data.reply,
          reply_source: data.reply_source,
          created_at: data.created_at,
          replied_at: data.replied_at,
        },
        ...messages.filter((item: any) => item.id !== data.id),
      ]);
      setHelpMessage('');
      
      // Refresh the messages list
      await fetchMyMessages();

      setTimeout(() => {
        setHelpStatus({ type: null, text: '' });
      }, 3000);
    } catch (err: any) {
      setHelpStatus({ type: 'error', text: err.message });
    } finally {
      setIsSendingHelp(false);
    }
  };

  const changeStudyMode = (mode: 'all' | 'due') => {
    setStudyMode(mode);
    setCurrentCardIndex(0);
    setIsFlipped(false);
  };

  const focusSection = (sectionId: string) => {
    document.getElementById(sectionId)?.scrollIntoView({ behavior: 'smooth' });
  };

  const changeAuthMode = (mode: 'login' | 'signup') => {
    setAuthMode(mode);
    setAuthError('');
    setAuthMessage('');
  };

  const openAuthForm = (mode: 'login' | 'signup') => {
    changeAuthMode(mode);
    if (window.innerWidth <= 760) {
      document.getElementById('auth-title')?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  };

  if (!user) {
    return (
      <main className="auth-page public-home">
        <div className="public-home-shell">
          <header className="public-nav">
            <div className="brand public-brand">
              <span className="brand-mark" aria-hidden="true">
                <span /><span /><span /><span />
              </span>
              <span>LinguaCards</span>
            </div>
            <nav className="public-nav-actions" aria-label="Account actions">
              <span>Already learning with us?</span>
              <button className="public-nav-link" type="button" onClick={() => openAuthForm('login')}>
                Sign in
              </button>
              <button className="public-nav-cta" type="button" onClick={() => openAuthForm('signup')}>
                Get started <span aria-hidden="true">→</span>
              </button>
            </nav>
          </header>

          <div className="auth-layout">
            <section className="auth-intro">
              <p className="auth-kicker">A FRIENDLIER WAY TO LEARN</p>
              <h1>Grow your vocabulary, one great word at a time.</h1>
              <p className="auth-description">
                Learn from the language you know, practice the one you want, and build a steady habit with personal flashcards.
              </p>
              <div className="landing-preview" role="group" aria-label="Example language flashcard">
                <div className="landing-preview-top">
                  <span>A SAMPLE FLASHCARD</span>
                  <span>YOUR WORD → YOUR LANGUAGE</span>
                </div>
                <div className="landing-preview-word">
                  <span>FRENCH</span>
                  <strong>Bonjour</strong>
                </div>
                <div className="landing-preview-answer">
                  <span className="landing-preview-swap" aria-hidden="true">↔</span>
                  <span className="landing-preview-translation">
                    <small>ENGLISH</small>
                    <strong>Hello</strong>
                  </span>
                  <span className="landing-preview-tag">READY TO REVIEW</span>
                </div>
              </div>
              <ul className="auth-benefits">
                <li><span>01</span><div><strong>Choose your languages</strong><small>Start with the words that matter to you.</small></div></li>
                <li><span>02</span><div><strong>Review at your pace</strong><small>Make a little progress whenever it suits you.</small></div></li>
              </ul>
            </section>

            <section className="auth-card" aria-labelledby="auth-title">
              <p className="auth-kicker">{authMode === 'login' ? 'YOUR STUDY SPACE' : 'GET STARTED'}</p>
              <h2 id="auth-title">{authMode === 'login' ? 'Welcome back' : 'Create your account'}</h2>
              <p className="auth-description">
                {authMode === 'login'
                  ? 'Sign in to pick up where you left off.'
                  : 'Save your words, track your reviews, and keep learning at your own pace.'}
              </p>
              <form onSubmit={handleLogin}>
                <label>
                  Email address
                  <input
                    type="email"
                    autoComplete="email"
                    placeholder="you@example.com"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                  />
                </label>
                <label>
                  Password
                  <input
                    type="password"
                    autoComplete={authMode === 'login' ? 'current-password' : 'new-password'}
                    placeholder="Enter your password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    minLength={6}
                    required
                  />
                </label>
                {authError && <p className="form-message error" role="alert">{authError}</p>}
                {authMessage && <p className="form-message success" role="status">{authMessage}</p>}
                <button className="primary-button auth-submit" type="submit" disabled={isAuthenticating}>
                  {isAuthenticating
                    ? 'Please wait...'
                    : authMode === 'login'
                      ? 'Sign in'
                      : 'Create account'}
                </button>
              </form>
              <p className="auth-footer">
                {authMode === 'login' ? 'New to LinguaCards?' : 'Already have an account?'}
                <button
                  className="auth-switch"
                  type="button"
                  onClick={() => changeAuthMode(authMode === 'login' ? 'signup' : 'login')}
                >
                  {authMode === 'login' ? 'Create an account' : 'Sign in'}
                </button>
              </p>
            </section>
          </div>
        </div>
      </main>
    );
  }

  const activeCard = filteredCards[currentCardIndex] ?? filteredCards[0];
  const cardNumber = filteredCards.length ? Math.min(currentCardIndex + 1, filteredCards.length) : 0;

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            <span /><span /><span /><span />
          </span>
          <span>LinguaCards</span>
        </div>

        <nav className="nav-list" aria-label="Main navigation">
          <button
            className={`nav-item ${studyMode === 'all' ? 'active' : ''}`}
            onClick={() => changeStudyMode('all')}
          >
            <span className="nav-icon" aria-hidden="true">▣</span>
            <span>Study</span>
          </button>
          <button
            className={`nav-item ${studyMode === 'due' ? 'active' : ''}`}
            onClick={() => changeStudyMode('due')}
          >
            <span className="nav-icon" aria-hidden="true">◷</span>
            <span>Due today</span>
            <b>{dueCount}</b>
          </button>
          <button className="nav-item" onClick={() => focusSection('cards-library')}>
            <span className="nav-icon" aria-hidden="true">▤</span>
            <span>My cards</span>
            <b>{cards.length}</b>
          </button>
        </nav>

        <div className="sidebar-section">
          <p>YOUR LANGUAGE PAIR</p>
          <div className="deck-link">
            <span className="deck-dot french" aria-hidden="true">A↔文</span>
            <span>{languageName(sourceLanguage)} → {languageName(targetLanguage)}</span>
          </div>
          <button className="text-button language-link" onClick={() => focusSection('card-editor')}>
            Change languages <span aria-hidden="true">→</span>
          </button>
        </div>

        <div className="sidebar-footer">
          <div className="profile">
            <div className="avatar" aria-hidden="true">
              {String(user.email || 'L').slice(0, 1).toUpperCase()}
            </div>
            <div>
              <strong title={user.email}>{user.email}</strong>
              <span>LEARNER ACCOUNT</span>
            </div>
            <button
              className="profile-logout"
              type="button"
              onClick={handleLogout}
              aria-label={isLoggingOut ? 'Signing out' : 'Sign out'}
              title="Sign out"
              disabled={isLoggingOut}
            >
              <span className="profile-logout-label">{isLoggingOut ? 'Signing out…' : 'Sign out'}</span>
              <span className="profile-logout-icon" aria-hidden="true">↗</span>
            </button>
          </div>
          {logoutError && <p className="profile-logout-error" role="alert">{logoutError}</p>}
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div>
            <p className="eyebrow">YOUR LEARNING SPACE</p>
            <h1>Study dashboard</h1>
          </div>
          <div className="top-actions">
            <button
              className="icon-button help-icon"
              onClick={() => { setIsHelpOpen(true); fetchMyMessages(); }}
              aria-label="Ask for help"
              title="Ask for help"
            >
              ?
            </button>
            <button className="primary-button" onClick={() => focusSection('card-editor')}>
              <span aria-hidden="true">＋</span> New flashcard
            </button>
          </div>
        </header>

        <div className="dashboard">
          <section className="study-column" aria-labelledby="study-heading">
            <div className="section-heading">
              <div>
                <p>STUDY SESSION</p>
                <h2 id="study-heading">{studyMode === 'all' ? 'Your flashcards' : 'Due for review'}</h2>
              </div>
              <div className="mode-switch" role="group" aria-label="Choose cards to study">
                <button
                  className={studyMode === 'all' ? 'mode-button active' : 'mode-button'}
                  onClick={() => changeStudyMode('all')}
                >
                  All
                </button>
                <button
                  className={studyMode === 'due' ? 'mode-button active' : 'mode-button'}
                  onClick={() => changeStudyMode('due')}
                >
                  Due <span>{dueCount}</span>
                </button>
              </div>
            </div>

            {error && <div className="state-banner error" role="alert">{error}</div>}
            {loading && <div className="state-banner" role="status">Loading your flashcards...</div>}

            {activeCard ? (
              <>
                <button
                  type="button"
                  className={`flashcard${isFlipped ? ' is-flipped' : ''}`}
                  onClick={() => setIsFlipped((flipped) => !flipped)}
                  aria-label={isFlipped ? 'Show the original side of the flashcard' : 'Reveal the translation'}
                  aria-pressed={isFlipped}
                >
                  <span className="flashcard-inner">
                    <span className="flashcard-face card-front" aria-hidden={isFlipped}>
                      <span className="card-top">
                        <span className="card-side-label">YOUR WORD</span>
                        <span className="card-count">{cardNumber}<span> / {filteredCards.length}</span></span>
                      </span>
                      <span className="card-center">
                        <span className="card-label">
                          {languageName(activeCard.source_language || sourceLanguage)}
                        </span>
                        <strong>{activeCard.front}</strong>
                      </span>
                      <span className="card-bottom">
                        <span className="flip-action">
                          Reveal answer <span aria-hidden="true">↻</span>
                        </span>
                        <span className="flip-hint">Click anywhere on the card to flip</span>
                      </span>
                    </span>
                    <span className="flashcard-face card-back" aria-hidden={!isFlipped}>
                      <span className="card-top">
                        <span className="card-side-label">TRANSLATION</span>
                        <span className="card-count">{cardNumber}<span> / {filteredCards.length}</span></span>
                      </span>
                      <span className="card-center">
                        <span className="card-label">
                          {languageName(activeCard.target_language || targetLanguage)}
                        </span>
                        <strong>{activeCard.back}</strong>
                      </span>
                      <span className="card-bottom">
                        <span className="flip-action">
                          Show prompt <span aria-hidden="true">↻</span>
                        </span>
                        <span className="flip-hint">Click anywhere on the card to flip back</span>
                      </span>
                    </span>
                  </span>
                </button>

                {isFlipped && (
                  <div className="rating-row" aria-label="Rate your answer">
                    <button className="rating-button again" onClick={() => handleRate('wrong')}>
                      <span>Need more practice</span><small>Again · 1 day</small>
                    </button>
                    <button className="rating-button good" onClick={() => handleRate('correct')}>
                      <span>Got it</span><small>Good · 3 days</small>
                    </button>
                  </div>
                )}

                <div className="card-navigation">
                  <button
                    className="text-button"
                    onClick={() => {
                      setIsFlipped(false);
                      setCurrentCardIndex((index) => (index > 0 ? index - 1 : filteredCards.length - 1));
                    }}
                  >
                    ← Previous
                  </button>
                  <span>{cardNumber} of {filteredCards.length} cards</span>
                  <button
                    className="text-button"
                    onClick={() => {
                      setIsFlipped(false);
                      setCurrentCardIndex((index) => (index < filteredCards.length - 1 ? index + 1 : 0));
                    }}
                  >
                    Next →
                  </button>
                </div>
              </>
            ) : (
              <div className="empty-state">
                <span className="empty-icon" aria-hidden="true">{studyMode === 'due' ? '✓' : '＋'}</span>
                <h3>{studyMode === 'due' && cards.length ? 'You’re all caught up' : 'Start your first deck'}</h3>
                <p>
                  {studyMode === 'due' && cards.length
                    ? 'No cards need review right now. Come back later to keep your progress going.'
                    : 'Create a flashcard in the language you speak. We’ll help with the translation.'}
                </p>
                <button className="primary-button" onClick={() => focusSection('card-editor')}>
                  Create a flashcard
                </button>
              </div>
            )}
          </section>

          <aside className="insights-column" aria-label="Learning overview">
            <div className="stat-grid">
              <article className="stat-card">
                <div className="stat-icon blue" aria-hidden="true">▤</div>
                <div><p>In your library</p><strong>{cards.length} cards</strong></div>
              </article>
              <article className="stat-card">
                <div className="stat-icon orange" aria-hidden="true">◷</div>
                <div><p>Ready to review</p><strong>{dueCount} today</strong></div>
              </article>
            </div>

            <section className="progress-card">
              <div className="progress-header">
                <div>
                  <p>TODAY’S FOCUS</p>
                  <strong>{dueCount ? `Review ${dueCount} ${dueCount === 1 ? 'card' : 'cards'}` : 'You’re all caught up'}</strong>
                </div>
                <span aria-hidden="true">{dueCount ? '→' : '✓'}</span>
              </div>
              <p className="focus-description">
                {dueCount
                  ? 'A short review today helps move vocabulary into long-term memory.'
                  : 'Add a few new words whenever you are ready to learn more.'}
              </p>
              {dueCount > 0 && (
                <button className="text-button" onClick={() => changeStudyMode('due')}>
                  Start review <span aria-hidden="true">→</span>
                </button>
              )}
            </section>

            <section className="cards-card" id="cards-library" aria-labelledby="library-heading">
              <header className="cards-header">
                <div><p>YOUR LIBRARY</p><strong id="library-heading">Flashcards</strong></div>
                <span className="library-count">{cards.length}</span>
              </header>
              {cards.length ? (
                <div className="card-list">
                  {cards.slice(0, 12).map((card, index) => (
                    <div className="mini-card-row" key={card.id}>
                      <button
                        className={`mini-card ${studyMode === 'all' && currentCardIndex === index ? 'selected' : ''}`}
                        onClick={() => {
                          setStudyMode('all');
                          setFilteredCards(cards);
                          setCurrentCardIndex(index);
                          setIsFlipped(false);
                        }}
                        aria-label={`Study ${card.front}`}
                      >
                        <span className="mini-language">{String(card.source_language || 'en').toUpperCase()}</span>
                        <span><strong>{card.front}</strong><small>{card.back}</small></span>
                        <span className="mini-arrow" aria-hidden="true">›</span>
                      </button>
                      <button
                        className="delete-card"
                        onClick={() => handleDelete(card.id)}
                        aria-label={`Delete ${card.front}`}
                        title="Delete flashcard"
                      >
                        ×
                      </button>
                    </div>
                  ))}
                  {cards.length > 12 && <p className="library-more">Showing 12 of {cards.length} cards</p>}
                </div>
              ) : (
                <p className="library-empty">Your saved flashcards will appear here.</p>
              )}
            </section>
          </aside>

          <section className="card-editor" id="card-editor" aria-labelledby="editor-heading">
            <div className="editor-heading">
              <div>
                <p className="eyebrow">BUILD YOUR VOCABULARY</p>
                <h2 id="editor-heading">Create a flashcard</h2>
                <p className="editor-description">Write a word or phrase. Its translation will appear automatically.</p>
              </div>
              <span className="language-pair-badge">
                {languageName(sourceLanguage)} <span aria-hidden="true">→</span> {languageName(targetLanguage)}
              </span>
            </div>

            <div className="language-controls">
              <label className="field-label">
                I speak
                <select
                  className="field-control"
                  value={sourceLanguage}
                  onChange={(e) => {
                    const nextSourceLanguage = e.target.value;
                    setSourceLanguage(nextSourceLanguage);
                    if (nextSourceLanguage === targetLanguage) {
                      setTargetLanguage(LANGUAGES.find((language) => language.code !== nextSourceLanguage)?.code ?? '');
                    }
                    setBack('');
                    setBackIsManuallyEdited(false);
                    setTranslationError('');
                    setIsTranslating(false);
                  }}
                >
                  {LANGUAGES.map((language) => (
                    <option key={language.code} value={language.code}>{language.name}</option>
                  ))}
                </select>
              </label>
              <span className="pair-arrow" aria-hidden="true">→</span>
              <label className="field-label">
                I want to learn
                <select
                  className="field-control"
                  value={targetLanguage}
                  onChange={(e) => {
                    setTargetLanguage(e.target.value);
                    setBack('');
                    setBackIsManuallyEdited(false);
                    setTranslationError('');
                    setIsTranslating(false);
                  }}
                >
                  {LANGUAGES.filter((language) => language.code !== sourceLanguage).map((language) => (
                    <option key={language.code} value={language.code}>{language.name}</option>
                  ))}
                </select>
              </label>
            </div>

            <form onSubmit={handleCreate} className="create-card-form">
              <label className="field-label">
                Word or phrase · {languageName(sourceLanguage)}
                <input
                  className="field-control"
                  type="text"
                  value={front}
                  onChange={(e) => {
                    setFront(e.target.value);
                    setBack('');
                    setBackIsManuallyEdited(false);
                    setTranslationError('');
                    setIsTranslating(false);
                  }}
                  placeholder="Type a word or phrase"
                  maxLength={500}
                  required
                />
              </label>
              <label className="field-label">
                Translation · {languageName(targetLanguage)}
                <input
                  className="field-control"
                  type="text"
                  value={back}
                  onChange={(e) => {
                    setBack(e.target.value);
                    setBackIsManuallyEdited(true);
                  }}
                  placeholder={isTranslating ? 'Translating…' : 'Translation appears here'}
                  maxLength={500}
                />
              </label>
              <div className="editor-footer">
                <div>
                  <p aria-live="polite" className={translationError ? 'translation-status error' : 'translation-status'}>
                    {isTranslating
                      ? 'Translating…'
                      : translationError
                        ? `${translationError}. You can enter the translation manually.`
                        : back
                          ? 'Translation ready. You can edit it.'
                          : 'Start typing to see the translation.'}
                  </p>
                  <p className="privacy-note">
                    Automatic translations are sent to MyMemory. Do not enter private information.
                  </p>
                </div>
                <button className="primary-button" type="submit">Save flashcard</button>
              </div>
            </form>
          </section>
        </div>
      </main>

      {isHelpOpen && (
        <div className="modal-backdrop" onClick={() => setIsHelpOpen(false)}>
          <section
            className="modal help-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="help-title"
            onClick={(e) => e.stopPropagation()}
          >
            <header className="modal-heading">
              <div>
                <p>LEARNER SUPPORT</p>
                <h2 id="help-title">Ask for help</h2>
              </div>
              <button onClick={() => setIsHelpOpen(false)} aria-label="Close help dialog">×</button>
            </header>

            <p className="help-intro">
              Tell us what you are learning and where you got stuck. The AI tutor will try to help.
            </p>
            <p className="help-privacy">
              Your question is sent to OpenAI for a reply. Do not include passwords or sensitive personal information.
            </p>

            {myMessages.length > 0 && (
              <div className="help-history">
                <p className="help-history-title">Your recent requests</p>
                {myMessages.map((msg: any) => (
                  <article className="help-message" key={msg.id}>
                    <p className="help-question">{msg.message}</p>
                    {msg.created_at && (
                      <p className="help-date">Sent {new Date(msg.created_at).toLocaleString()}</p>
                    )}
                    {msg.reply ? (
                      <div className="help-reply">
                        <strong>{msg.reply_source === 'ai' ? 'AI tutor' : 'Support team'}</strong>
                        <p>{msg.reply}</p>
                      </div>
                    ) : (
                      <p className="help-pending">Waiting for a reply</p>
                    )}
                  </article>
                ))}
              </div>
            )}

            <label className="field-label" htmlFor="help-message">
              Your question
              <textarea
                id="help-message"
                className="field-control help-textarea"
                value={helpMessage}
                onChange={(e) => setHelpMessage(e.target.value)}
                placeholder="Describe the word, phrase, or concept you need help with."
                maxLength={2000}
              />
            </label>
            <p className="character-count">{helpMessage.length}/2000</p>

            {helpStatus.type && (
              <div className={`form-message ${helpStatus.type}`} role={helpStatus.type === 'error' ? 'alert' : 'status'}>
                {helpStatus.text}
              </div>
            )}

            <div className="modal-actions">
              <button
                className="cancel-button"
                onClick={() => { setIsHelpOpen(false); setHelpStatus({ type: null, text: '' }); }}
              >
                Close
              </button>
              <button className="primary-button" onClick={handleSendHelp} disabled={isSendingHelp}>
                {isSendingHelp ? 'Sending...' : 'Send question'}
              </button>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}