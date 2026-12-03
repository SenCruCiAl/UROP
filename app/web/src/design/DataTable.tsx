import { useMemo, useState, type ReactNode } from 'react';
import { ChevronDown, ChevronUp, ChevronsUpDown } from 'lucide-react';
import s from './design.module.css';

export interface Column<T> {
  key: string;
  header: string;
  render: (row: T) => ReactNode;
  /** Provide to make the column sortable. */
  sortValue?: (row: T) => string | number;
}

type Sort = { key: string; dir: 'asc' | 'desc' } | null;

/** Sortable table. Sort controls are real buttons inside <th>, so they are reachable with Tab and work with Enter/Space. */
export function DataTable<T>({
  caption,
  columns,
  rows,
  rowKey,
  initialSort = null,
}: {
  caption: string;
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  initialSort?: Sort;
}) {
  const [sort, setSort] = useState<Sort>(initialSort);

  const sorted = useMemo(() => {
    const col = sort && columns.find((c) => c.key === sort.key);
    if (!sort || !col?.sortValue) return rows;
    const get = col.sortValue;
    const mul = sort.dir === 'asc' ? 1 : -1;
    return [...rows].sort((a, b) => {
      const va = get(a);
      const vb = get(b);
      return (typeof va === 'number' && typeof vb === 'number' ? va - vb : String(va).localeCompare(String(vb))) * mul;
    });
  }, [rows, columns, sort]);

  const toggle = (key: string) =>
    setSort((prev) => (prev?.key === key ? { key, dir: prev.dir === 'asc' ? 'desc' : 'asc' } : { key, dir: 'asc' }));

  return (
    <div className={s.tableWrap}>
      <table className={s.table}>
        <caption>{caption}</caption>
        <thead>
          <tr>
            {columns.map((c) => {
              const dir = sort && sort.key === c.key ? sort.dir : null;
              const ariaSort = dir ? (dir === 'asc' ? 'ascending' : 'descending') : c.sortValue ? 'none' : undefined;
              const Icon = !dir ? ChevronsUpDown : dir === 'asc' ? ChevronUp : ChevronDown;
              return (
                <th key={c.key} scope="col" aria-sort={ariaSort}>
                  {c.sortValue ? (
                    <button type="button" className={s.sortButton} onClick={() => toggle(c.key)}>
                      {c.header}
                      <Icon size={14} aria-hidden="true" />
                    </button>
                  ) : (
                    c.header
                  )}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {sorted.map((row) => (
            <tr key={rowKey(row)}>
              {columns.map((c) => (
                <td key={c.key}>{c.render(row)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
