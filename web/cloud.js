/* Invite-only mode: Firebase Auth (Google) + Firestore. Loaded only when
   firebase-config.js sets window.BULLSEYE_CLOUD; without it the page reads
   local puzzles/*.json (the private playtest copy).
   connect(config, onState) calls onState({state, email?, msg?, source?}) with
   state "loading" | "signedOut" | "notMember" | "member" | "error". */
const V = "10.12.2"; // same SDK version as Iron Ledger

const MSG = {
  "auth/popup-closed-by-user": "Sign-in window closed.",
  "auth/popup-blocked": "The browser blocked the sign-in window. Allow pop-ups and try again.",
  "auth/unauthorized-domain": "Sign-in isn't allowed from this web address yet.",
  "auth/operation-not-allowed": "Google sign-in isn't switched on for this app yet.",
  "auth/network-request-failed": "No connection. Try again when you're online.",
};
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
  const signIn = () => A.signInWithPopup(auth, new A.GoogleAuthProvider())
    .catch(e => onState({ state: "signedOut", msg: friendly(e), signIn }));
  const signOut = () => A.signOut(auth);

  A.onAuthStateChanged(auth, async user => {
    if (!user) return onState({ state: "signedOut", signIn });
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
