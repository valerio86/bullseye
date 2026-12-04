/* Invite-only mode: Firebase Auth + Firestore. Loaded only when
   firebase-config.js sets window.BULLSEYE_CLOUD; without it the page reads
   local puzzles/*.json (the private playtest copy).
   connect(config, onState) calls onState({state, ...}) with state:
     "loading" | "signedOut" | "verify" | "notMember" | "error" | "member"
   Sign-in: Google, or email + password for any address (console:
   Authentication -> Sign-in method -> Email/Password). Password accounts must
   verify their email first: firestore.rules only accepts verified emails. */
const V = "10.12.2"; // same SDK version as Iron Ledger

const MSG = {
  "auth/popup-closed-by-user": "Sign-in window closed.",
  "auth/popup-blocked": "The browser blocked the sign-in window. Allow pop-ups and try again.",
  "auth/unauthorized-domain": "Sign-in isn't allowed from this web address yet.",
  "auth/operation-not-allowed": "That sign-in method isn't switched on for this app yet.",
  "auth/network-request-failed": "No connection. Try again when you're online.",
  "auth/invalid-email": "That email doesn't look right.",
  "auth/invalid-credential": "Wrong email or password. New here? Use Create account.",
  "auth/wrong-password": "Wrong email or password.",
  "auth/user-not-found": "No account with that email yet. Use Create account.",
  "auth/email-already-in-use": "There's already an account with that email. Use Sign in.",
  "auth/weak-password": "Use at least 6 characters for the password.",
  "auth/missing-password": "Type a password.",
  "auth/too-many-requests": "Too many tries. Wait a few minutes.",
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
  const here = location.origin + location.pathname;
  const norm = e => (e || "").trim().toLowerCase();

  const signedOut = msg => onState({ state: "signedOut", msg, google, emailSignIn, emailCreate, resetPassword });
  const google = () => A.signInWithPopup(auth, new A.GoogleAuthProvider()).catch(e => signedOut(friendly(e)));
  const emailSignIn = (email, pw) => A.signInWithEmailAndPassword(auth, norm(email), pw || "")
    .catch(e => signedOut(friendly(e)));
  const emailCreate = (email, pw) => A.createUserWithEmailAndPassword(auth, norm(email), pw || "")
    .then(c => A.sendEmailVerification(c.user, { url: here }))
    .catch(e => signedOut(friendly(e)));
  const resetPassword = email => {
    if (!norm(email)) return signedOut("Type your email first, then press Forgot password.");
    return A.sendPasswordResetEmail(auth, norm(email), { url: here })
      .then(() => signedOut(`If ${norm(email)} has an account, a password reset link is on its way.`))
      .catch(e => signedOut(friendly(e)));
  };
  const signOut = () => A.signOut(auth);

  async function check(user) {
    const email = norm(user.email);
    if (!user.emailVerified) {
      // Password accounts: wait for the verification link to be clicked.
      const show = msg => onState({ state: "verify", email, recheck, resend, signOut, msg });
      const recheck = async () => {
        await user.reload();
        if (auth.currentUser?.emailVerified) {
          await auth.currentUser.getIdToken(true); // refresh so the rules see email_verified
          return check(auth.currentUser);
        }
        show("Not verified yet. Click the link in the email first (check spam too).");
      };
      const resend = () => A.sendEmailVerification(user, { url: here })
        .then(() => show("Sent again."))
        .catch(e => show(friendly(e)));
      return show();
    }
    onState({ state: "loading", email });
    // A token issued before the email was verified still says
    // email_verified=false for up to an hour, and the rules refuse every read.
    // Refresh it first; on a refusal, refresh once more and retry.
    try {
      if (!(await user.getIdTokenResult()).claims.email_verified) await user.getIdToken(true);
      let me;
      try {
        me = await F.getDoc(F.doc(db, "members", email));
      } catch (e) {
        if (e.code !== "permission-denied") throw e;
        await user.getIdToken(true);
        me = await F.getDoc(F.doc(db, "members", email));
      }
      if (!me.exists()) return onState({ state: "notMember", email, signOut });
    } catch (e) {
      // With a fresh, verified token a refusal can only mean: not invited.
      if (e.code === "permission-denied") return onState({ state: "notMember", email, signOut });
      return onState({ state: "error", email, signOut, msg: `Couldn't reach the puzzles (${e.code || e.message}). Try reloading.` });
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
  }

  A.onAuthStateChanged(auth, user => (user ? check(user) : signedOut()));
}
