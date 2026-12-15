import type { ButtonHTMLAttributes, ReactNode } from 'react';
import { Link, type LinkProps } from 'react-router-dom';
import type { LucideIcon } from 'lucide-react';
import s from './design.module.css';

export type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger';

interface CommonProps {
  variant?: ButtonVariant;
  size?: 'md' | 'small';
  icon?: LucideIcon;
  children: ReactNode;
}

const cls = (variant: ButtonVariant, size: 'md' | 'small', extra?: string) =>
  [s.button, s[variant], size === 'small' ? s.small : '', extra ?? ''].filter(Boolean).join(' ');

export function Button({
  variant = 'secondary',
  size = 'md',
  icon: Icon,
  children,
  className,
  type = 'button',
  ...rest
}: CommonProps & Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'children'>) {
  return (
    <button type={type} className={cls(variant, size, className)} {...rest}>
      {Icon && <Icon size={16} aria-hidden="true" />}
      {children}
    </button>
  );
}

/** Navigation styled as a button. Use for "go somewhere", Button for "do something". */
export function ButtonLink({
  variant = 'secondary',
  size = 'md',
  icon: Icon,
  children,
  className,
  ...rest
}: CommonProps & Omit<LinkProps, 'children'>) {
  return (
    <Link className={cls(variant, size, className)} {...rest}>
      {Icon && <Icon size={16} aria-hidden="true" />}
      {children}
    </Link>
  );
}

export function IconButton({
  label,
  icon: Icon,
  className,
  type = 'button',
  ...rest
}: { label: string; icon: LucideIcon } & Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'children' | 'aria-label'>) {
  return (
    <button type={type} aria-label={label} title={label} className={[s.iconButton, className ?? ''].join(' ')} {...rest}>
      <Icon size={18} aria-hidden="true" />
    </button>
  );
}
