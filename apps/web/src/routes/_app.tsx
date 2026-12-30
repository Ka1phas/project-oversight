/**
 * The pathless app layout: header with navigation and the language switcher.
 * Every page lives under `routes/_app/` and renders through this <Outlet />.
 */

import { Link, Outlet, createFileRoute } from "@tanstack/react-router";

import { LocaleSwitcher } from "@/components/locale-switcher";
import { LocaleProvider, useT } from "@/i18n/locale";
import { ThemeProvider } from "@/theme";

const navItems = [
  { to: "/today", key: "nav.today" },
  { to: "/projects", key: "nav.projects" },
  { to: "/tasks", key: "nav.tasks" },
  { to: "/calendar", key: "nav.calendar" },
  { to: "/search", key: "nav.search" },
  { to: "/habits", key: "nav.habits" },
  { to: "/trash", key: "nav.trash" },
  { to: "/settings", key: "nav.settings" },
] as const;

const Header = () => {
  const t = useT();

  return (
    <header className="sticky top-0 z-40 border-b border-gray-200 bg-white/90 backdrop-blur dark:border-gray-700 dark:bg-gray-900/90">
      <div className="mx-auto flex max-w-6xl items-center gap-6 px-4 py-3">
        <Link to="/projects" className="text-lg font-semibold text-gray-900 dark:text-gray-100">
          {t("app.name")}
        </Link>
        <nav className="flex flex-1 items-center gap-1">
          {navItems.map(({ to, key }) => (
            <Link
              key={to}
              to={to}
              className="rounded-md px-3 py-1.5 text-sm font-medium text-gray-600 hover:bg-gray-100 hover:text-gray-900 dark:text-gray-300 dark:hover:bg-gray-800 dark:hover:text-gray-100"
              activeProps={{ className: "bg-gray-100 text-gray-900 dark:bg-gray-800 dark:text-gray-100" }}
            >
              {t(key)}
            </Link>
          ))}
        </nav>
        <LocaleSwitcher />
      </div>
    </header>
  );
};

const AppLayout = () => (
  <ThemeProvider>
    <LocaleProvider>
      <div className="min-h-full bg-gray-50 text-gray-900 dark:bg-gray-950 dark:text-gray-100">
        <Header />
        <main className="mx-auto max-w-6xl px-4 py-6">
          <Outlet />
        </main>
      </div>
    </LocaleProvider>
  </ThemeProvider>
);

export const Route = createFileRoute("/_app")({
  component: AppLayout,
});
