import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { createPortal } from "react-dom";

import { StarField } from "./StarField";

interface ShellContextValue {
  actionSlot: HTMLElement | null;
  setIsFocusMode: (isFocusMode: boolean) => void;
}

const ShellContext = createContext<ShellContextValue | null>(null);

function useShell(): ShellContextValue {
  const shell = useContext(ShellContext);
  if (!shell) {
    throw new Error("Shell components must be rendered inside AppShell.");
  }
  return shell;
}

/** Renders the action of the current workspace in the right side of the header. */
export function HeaderAction({ children }: { children: ReactNode }) {
  const { actionSlot } = useShell();
  return actionSlot ? createPortal(children, actionSlot) : null;
}

/** Hides the global navigation while `isActive`, for distraction-free screens. */
export function useFocusMode(isActive: boolean): void {
  const { setIsFocusMode } = useShell();
  useEffect(() => {
    setIsFocusMode(isActive);
    return () => setIsFocusMode(false);
  }, [isActive, setIsFocusMode]);
}

interface AppShellProps<Key extends string> {
  navItems: ReadonlyArray<{ id: Key; label: string }>;
  activeItem: Key;
  onNavigate: (item: Key) => void;
  children: ReactNode;
}

export function AppShell<Key extends string>({
  navItems,
  activeItem,
  onNavigate,
  children,
}: AppShellProps<Key>) {
  const [actionSlot, setActionSlot] = useState<HTMLElement | null>(null);
  const [isFocusMode, setIsFocusMode] = useState<boolean>(false);
  const shell = useMemo<ShellContextValue>(
    () => ({ actionSlot, setIsFocusMode }),
    [actionSlot],
  );

  return (
    <ShellContext.Provider value={shell}>
      <StarField />
      <div className="app-shell">
        <header className="app-header" hidden={isFocusMode}>
          <span className="brand-title">Second Brain</span>
          <nav className="nav-capsule" aria-label="Workspace">
            {navItems.map((item) => (
              <button
                key={item.id}
                type="button"
                className="nav-item"
                aria-current={activeItem === item.id ? "page" : undefined}
                onClick={() => onNavigate(item.id)}
              >
                {item.label}
              </button>
            ))}
          </nav>
          <div className="header-action" ref={setActionSlot} />
        </header>
        <main className="content">{children}</main>
      </div>
    </ShellContext.Provider>
  );
}
