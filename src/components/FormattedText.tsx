import React from 'react';

interface FormattedTextProps {
  text: string;
  className?: string;
  codeClassName?: string;
}

const isTableRow = (line: string): boolean => {
  const trimmed = line.trim();
  return trimmed.startsWith('|') && trimmed.endsWith('|') && trimmed.length >= 3;
};

const isTableSeparator = (line: string): boolean => {
  const trimmed = line.trim();
  if (!isTableRow(trimmed)) return false;
  const cells = trimmed.slice(1, -1).split('|').map(c => c.trim());
  return cells.length > 0 && cells.every(c => /^:?-{3,}:?$/.test(c));
};

const parseTableCells = (line: string): string[] =>
  line.trim().slice(1, -1).split('|').map(c => c.trim());

/**
 * Renders inline backtick code spans (`...`) within a plain text string.
 */
const renderInlineCode = (text: string, keyPrefix: string): React.ReactNode => {
  if (!text.includes('`')) return text;
  const segments = text.split(/(`[^`\n]+`)/g);
  return segments.map((seg, idx) => {
    if (seg.startsWith('`') && seg.endsWith('`') && seg.length > 2) {
      return (
        <code
          key={`${keyPrefix}-ic-${idx}`}
          className="px-1.5 py-0.5 mx-0.5 rounded bg-slate-500/10 dark:bg-slate-400/15 border border-slate-500/20 dark:border-slate-400/25 font-mono text-[0.9em]"
        >
          {seg.slice(1, -1)}
        </code>
      );
    }
    return <React.Fragment key={`${keyPrefix}-it-${idx}`}>{seg}</React.Fragment>;
  });
};

/**
 * Renders prose blocks containing optional Markdown tables alongside plain text.
 */
const renderProseWithTables = (block: string, keyPrefix: string): React.ReactNode => {
  const lines = block.split(/\r?\n/);
  const nodes: React.ReactNode[] = [];
  let textBuffer: string[] = [];
  let i = 0;

  const flushText = () => {
    const joined = textBuffer.join('\n').replace(/^\n+|\n+$/g, '');
    if (joined) {
      nodes.push(
        <div key={`${keyPrefix}-t-${nodes.length}`} className="whitespace-pre-wrap">
          {renderInlineCode(joined, `${keyPrefix}-t-${nodes.length}`)}
        </div>
      );
    }
    textBuffer = [];
  };

  while (i < lines.length) {
    if (
      i + 1 < lines.length &&
      isTableRow(lines[i]) &&
      isTableSeparator(lines[i + 1])
    ) {
      flushText();
      const headers = parseTableCells(lines[i]);
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length && isTableRow(lines[i])) {
        rows.push(parseTableCells(lines[i]));
        i += 1;
      }

      nodes.push(
        <div
          key={`${keyPrefix}-tbl-${nodes.length}`}
          className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900/70 shadow-sm my-1 font-normal"
        >
          <table className="w-full min-w-max border-collapse text-xs sm:text-sm text-left">
            <thead>
              <tr className="bg-slate-100 dark:bg-slate-800/90 border-b border-slate-200 dark:border-slate-700">
                {headers.map((cell, cIdx) => (
                  <th
                    key={cIdx}
                    className="px-3 py-2 font-bold text-slate-700 dark:text-slate-200 whitespace-nowrap border-r last:border-r-0 border-slate-200/80 dark:border-slate-700/80"
                  >
                    {renderInlineCode(cell, `${keyPrefix}-th-${cIdx}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, rIdx) => (
                <tr
                  key={rIdx}
                  className="border-b last:border-b-0 border-slate-100 dark:border-slate-800 even:bg-slate-50/70 dark:even:bg-slate-800/40"
                >
                  {headers.map((_, cIdx) => (
                    <td
                      key={cIdx}
                      className={`px-3 py-2 whitespace-nowrap border-r last:border-r-0 border-slate-100 dark:border-slate-800 ${
                        cIdx === 0
                          ? 'font-semibold text-slate-800 dark:text-slate-100'
                          : 'text-slate-700 dark:text-slate-300'
                      }`}
                    >
                      {renderInlineCode(row[cIdx] ?? '', `${keyPrefix}-td-${rIdx}-${cIdx}`)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    } else {
      textBuffer.push(lines[i]);
      i += 1;
    }
  }

  flushText();
  return nodes;
};

/**
 * Renders question or option text, converting fenced code blocks (```...```),
 * inline code spans (`...`), and Markdown tables into styled responsive blocks
 * while preserving whitespace in regular prose.
 */
export const FormattedText: React.FC<FormattedTextProps> = ({
  text,
  className = '',
  codeClassName = ''
}) => {
  const hasCode = text.includes('```');
  const hasPipe = text.includes('|');
  const hasInlineCode = text.includes('`');

  if (!hasCode && !hasPipe && !hasInlineCode) {
    return <span className={`whitespace-pre-wrap ${className}`}>{text}</span>;
  }

  if (!hasCode && !hasPipe && hasInlineCode) {
    return (
      <span className={`whitespace-pre-wrap ${className}`}>
        {renderInlineCode(text, 'inline')}
      </span>
    );
  }

  const parts = hasCode ? text.split(/(```[\s\S]*?```)/g) : [text];

  return (
    <div className={`space-y-2.5 ${className}`}>
      {parts.map((part, idx) => {
        if (!part) return null;

        if (part.startsWith('```') && part.endsWith('```')) {
          const inner = part.slice(3, -3).replace(/^[a-zA-Z0-9_-]*\r?\n/, '').replace(/\r?\n$/, '');
          return (
            <pre
              key={idx}
              className={`p-3.5 rounded-xl bg-slate-900 dark:bg-slate-950 text-slate-100 font-mono text-xs sm:text-sm overflow-x-auto border border-slate-700/70 leading-relaxed whitespace-pre ${codeClassName}`}
            >
              <code>{inner}</code>
            </pre>
          );
        }

        const trimmed = part.replace(/^\r?\n+|\r?\n+$/g, '');
        if (!trimmed) return null;

        if (!trimmed.includes('|')) {
          return (
            <div key={idx} className="whitespace-pre-wrap">
              {renderInlineCode(trimmed, `p-${idx}`)}
            </div>
          );
        }

        return (
          <React.Fragment key={idx}>
            {renderProseWithTables(trimmed, `p-${idx}`)}
          </React.Fragment>
        );
      })}
    </div>
  );
};
