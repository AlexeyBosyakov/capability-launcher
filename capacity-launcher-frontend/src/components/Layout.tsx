import { Link, Outlet } from 'react-router'

export function Layout() {
  return (
    <>
      <header className="topbar">
        <Link to="/" className="brand">
          Capability Launcher
        </Link>
        <Link to="/capabilities/new" className="button primary">
          Publish capability
        </Link>
      </header>
      <main className="content">
        <Outlet />
      </main>
    </>
  )
}
