/* Invite-only mode: Firebase Auth (Google) + Firestore. Loaded only when
   firebase-config.js sets window.BULLSEYE_CLOUD; without it the page reads
   local puzzles/*.json (the private playtest copy).
   connect(config, onState) calls onState({state, email?, msg?, source?}) with
   state "loading" | "signedOut" | "linkSent" | "confirmEmail" | "notMember" | "member".
   Sign-in: Google, or a one-time link emailed to any address (no account or
   password needed; console: Authentication -> Sign-in method -> Email/Password
   -> "Email link (passwordless sign-in)"). */
const V = "10.12.2"; // same SDK version as Iron Ledger

const MSG = {
  "auth/popup-closed-by-user": "Sign-in window closed.",
  "auth/popup-blocked": "The browser blocked the sign-in window. Allow pop-ups and try again.",
  "auth/unauthorized-domain": "Sign-in isn't allowed from this web address yet.",
  "auth/operation-not-allowed": "That sign-in method isn't switched on for this app yet.",
  "auth/network-request-failed": "No connection. Try again when you're online.",
  "auth/invalid-email": "That email doesn't look right.",
  "auth/invalid-action-code": "That sign-in link has expired or was already used. Ask for a new one.",
  "auth/expired-action-code": "That sign-in link has expired. Ask for a new one.",
  "auth/too-many-requests": "Too many tries. Wait a few minutes.",
};
const EMAIL_KEY = "bullseye-signin-email";
const friendly = e => MSG[e?.code] || e?.message || "Something went wrong.";

export async function connect(config, onState) {
  const base = `https://www.gstatic.com/firebasejs/${V}/`;
  const [{ initializeApp }, A, F] = await Promise.all([
    import(`${base}firebase-app.js`),
    import(`${base}firebase-auth.js`),
    import(`${base}firebase-firestore.js`),
  ]);
  const app = initializeApp(config);
  const auth = A.getAuth(app);
  const db = F.getFirestore(app);
  const here = location.origin + location.pathname;
  const signedOut = msg => onState({ state: "signedOut", msg, signIn, sendLink });
  const signIn = () => A.signInWithPopup(auth, new A.GoogleAuthProvider())
    .catch(e => signedOut(friendly(e)));
  const sendLink = email => {
    email = (email || "").trim().toLowerCase();
    if (!email) return signedOut("Type your email first.");
    return A.sendSignInLinkToEmail(auth, email, { url: here, handleCodeInApp: true })
      .then(() => { try { localStorage.setItem(EMAIL_KEY, email); } catch (e) {}
                    onState({ state: "linkSent", email, signIn, sendLink }); })
      .catch(e => signedOut(friendly(e)));
  };
  const signOut = () => A.signOut(auth);

  // Arriving from an emailed link: finish signing in.
  if (A.isSignInWithEmailLink(auth, location.href)) {
    const finish = email => A.signInWithEmailLink(auth, (email || "").trim().toLowerCase(), location.href)
      .then(() => { try { localStorage.removeItem(EMAIL_KEY); } catch (e) {}
                    history.replaceState(null, "", here); })
      .catch(e => { history.replaceState(null, "", here); signedOut(friendly(e)); });
    let saved = null;
    try { saved = localStorage.getItem(EMAIL_KEY); } catch (e) {}
    if (saved) finish(saved);
    else onState({ state: "confirmEmail", finish }); // link opened on another device/browser
  }

  A.onAuthStateChanged(auth, async user => {
    if (!user) {
      if (A.isSignInWithEmailLink(auth, location.href)) return; // finishing a link sign-in
      return signedOut();
    }
    const email = (user.email || "").toLowerCase();
    onState({ state: "loading", email });
    try {
      const me = await F.getDoc(F.doc(db, "members", email));
      if (!me.exists()) return onState({ state: "notMember", email, signOut });
    } catch (e) {
      return onState({ state: "notMember", email, signOut });
    }
    const source = {
      async index() {
        const snap = await F.getDoc(F.doc(db, "meta", "index"));
        const now = Date.now();
        return (snap.data()?.weeks || [])
          .filter(w => w.opens.toMillis() <= now)
          .map(w => w.id).sort().reverse();
      },
      async week(id) {
        const snap = await F.getDoc(F.doc(db, "weeks", id));
        return JSON.parse(snap.data().d);
      },
      saveResult(week, level, r) {
        const key = `${week}_${level}`.replace(/\//g, "-");
        return F.setDoc(F.doc(db, "results", key, "players", user.uid), {
          name: user.displayName || email.split("@")[0],
          checks: r.checks, solved: !!r.solved, gaveUp: !!r.gaveUp,
          at: F.serverTimestamp(),
        }).catch(() => {}); // a missed result never blocks play
      },
    };
    onState({ state: "member", email, name: user.displayName, source, signOut });
  });
}
