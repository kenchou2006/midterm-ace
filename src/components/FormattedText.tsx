import React from 'react';

interface FormattedTextProps {
  text: string;
  className?: string;
  codeClassName?: string;
}

/**
 * Renders question or option text, converting fenced code blocks (```...```)
 * into styled monospace blocks while preserving whitespace in regular prose.
 */
export const FormattedText: React.FC<FormattedTextProps> = ({
  text,
  className = '',
  codeClassName = ''
}) => {
  if (!text.includes('```')) {
    return <span className={`whitespace-pre-wrap ${className}`}>{text}</span>;
  }

  const parts = text.split(/(```[\s\S]*?```)/g);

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

        return (
          <div key={idx} className="whitespace-pre-wrap">
            {trimmed}
          </div>
        );
      })}
    </div>
  );
};
