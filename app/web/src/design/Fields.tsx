import { useId, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes } from 'react';
import { CircleAlert } from 'lucide-react';
import s from './design.module.css';

interface FieldChrome {
  label: string;
  hint?: string;
  error?: string;
}

function describedBy(hintId: string, errorId: string, hint?: string, error?: string) {
  return [hint ? hintId : '', error ? errorId : ''].filter(Boolean).join(' ') || undefined;
}

export function TextField({ label, hint, error, id, className, ...rest }: FieldChrome & InputHTMLAttributes<HTMLInputElement>) {
  const auto = useId();
  const inputId = id ?? auto;
  return (
    <div className={[s.field, className ?? ''].join(' ')}>
      <label className={s.label} htmlFor={inputId}>
        {label}
      </label>
      <input
        id={inputId}
        className={s.input}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy(`${inputId}-hint`, `${inputId}-err`, hint, error)}
        {...rest}
      />
      {hint && (
        <span id={`${inputId}-hint`} className={s.hint}>
          {hint}
        </span>
      )}
      {error && (
        <span id={`${inputId}-err`} className={s.fieldError}>
          <CircleAlert size={14} aria-hidden="true" />
          {error}
        </span>
      )}
    </div>
  );
}

export interface SelectOption {
  value: string;
  label: string;
}

export function Select({
  label,
  hint,
  options,
  id,
  className,
  ...rest
}: Omit<FieldChrome, 'error'> & { options: SelectOption[] } & SelectHTMLAttributes<HTMLSelectElement>) {
  const auto = useId();
  const selectId = id ?? auto;
  return (
    <div className={[s.field, className ?? ''].join(' ')}>
      <label className={s.label} htmlFor={selectId}>
        {label}
      </label>
      <select id={selectId} className={s.select} aria-describedby={hint ? `${selectId}-hint` : undefined} {...rest}>
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
      {hint && (
        <span id={`${selectId}-hint`} className={s.hint}>
          {hint}
        </span>
      )}
    </div>
  );
}

export function Checkbox({
  label,
  hint,
  id,
  ...rest
}: { label: ReactNode; hint?: string } & Omit<InputHTMLAttributes<HTMLInputElement>, 'type'>) {
  const auto = useId();
  const boxId = id ?? auto;
  return (
    <div className={s.field}>
      <label className={s.checkbox} htmlFor={boxId}>
        <input id={boxId} type="checkbox" aria-describedby={hint ? `${boxId}-hint` : undefined} {...rest} />
        <span>{label}</span>
      </label>
      {hint && (
        <span id={`${boxId}-hint`} className={s.hint}>
          {hint}
        </span>
      )}
    </div>
  );
}
