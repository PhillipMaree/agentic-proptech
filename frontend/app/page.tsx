import { auth, signIn, signOut } from "@/auth";
import ChatPane from "@/components/ChatPane";

export default async function Home() {
  const session = await auth();

  return (
    <>
      <header className="bar">
        <div>
          <h1>agentic-proptech</h1>
          <div className="muted">building discovery · tenant-scoped · Keycloak-secured</div>
        </div>
        {session?.user ? (
          <form
            action={async () => {
              "use server";
              await signOut();
            }}
          >
            <span className="muted" style={{ marginRight: 12 }}>{session.user.email ?? session.user.name}</span>
            <button className="secondary" type="submit">Sign out</button>
          </form>
        ) : (
          <form
            action={async () => {
              "use server";
              await signIn("keycloak");
            }}
          >
            <button type="submit">Sign in</button>
          </form>
        )}
      </header>

      {session?.user ? (
        <ChatPane />
      ) : (
        <p className="muted">Sign in with Keycloak to ask about your building portfolio.</p>
      )}
    </>
  );
}
