/** Красный бейдж-счётчик в правом верхнем углу пункта навигации шапки. */
type NavLinkBadgeProps = {
  count: number;
  ariaLabel: string;
};

export function NavLinkBadge({ count, ariaLabel }: NavLinkBadgeProps) {
  if (count <= 0) return null;

  return (
    <span className="nav-link-badge" aria-label={ariaLabel}>
      {count > 99 ? "99+" : count}
    </span>
  );
}
