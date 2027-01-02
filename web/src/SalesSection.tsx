import { useState, type SubmitEvent } from "react";

import { useReadSales, useSales, type House, type Sale } from "./api";
import { RemoveButton } from "./editor/RemoveButton";
import { formatDate, formatNumber, parseNumber } from "./format";
import { texts } from "./texts";

/** The earlier sales of a home, which the user copies from OIS or types, and the asking price beside them. */
export function SalesSection({ house }: { house: House }) {
  const { sales } = house;
  const words = texts().home.sales;
  const { mutate, isPending, error } = useSales(house.id);
  const add = (more: Sale[]) => {
    const isNew = (one: Sale) => !sales.some(({ date, price }) => date === one.date && price === one.price);
    mutate([...sales, ...more.filter(isNew)]);
  };
  return (
    <section aria-labelledby="sales">
      <h3 id="sales">{words.title}</h3>
      {sales.length === 0 && <p>{words.none}</p>}
      <SinceLastSale house={house} />
      {sales.length > 0 && (
        <table className="lines">
          <tbody>
            {sales.map((sale, index) => (
              <tr key={`${sale.date} ${sale.price}`}>
                <th scope="row">
                  {formatDate(sale.date)}
                  {sale.note && <small>{sale.note}</small>}
                  <label>
                    <input
                      type="checkbox"
                      checked={!sale.is_normal}
                      disabled={isPending}
                      onChange={(event) => {
                        mutate(sales.with(index, { ...sale, is_normal: !event.target.checked }));
                      }}
                    />
                    {words.notNormal}
                  </label>
                </th>
                <td>
                  {kr(sale.price)}
                  <RemoveButton
                    label={words.remove(formatDate(sale.date))}
                    onRemove={() => {
                      mutate(sales.toSpliced(index, 1));
                    }}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <FromOis number={house.surroundings.property?.found?.number ?? null} onAdd={add} />
      <NewSale onAdd={add} />
      {error && <p role="alert">{words.cannotStore(error.message)}</p>}
      <small>{words.onlyHere}</small>
    </section>
  );
}

function SinceLastSale({ house }: { house: House }) {
  const words = texts().home.sales;
  const since = house.since_last_sale;
  if (!since) return null;
  const { date, difference, change, yearly, market, market_until, market_credit } = since;
  return (
    <>
      <p>
        {words.askingVsLast(
          kr(Math.abs(difference)),
          difference < 0 ? words.below : words.above,
          formatDate(date),
          percent(change),
        )}
        {yearly !== null && words.perYear(percent(yearly))}
      </p>
      {market !== null && market_until && (
        <p>
          {words.market(percent(market), texts().home.sales.quarter(market_until))}{" "}
          <small>{market_credit}</small>
        </p>
      )}
    </>
  );
}

/** OIS allows single lookups by hand only. So the user opens the page and copies it, and we read the copy. */
function FromOis({ number, onAdd }: { number: number | null; onAdd: (sales: Sale[]) => void }) {
  const [text, setText] = useState("");
  const words = texts().home.sales.ois;
  const { mutate: read, data: found, error, reset } = useReadSales();
  const clear = () => {
    setText("");
    reset();
  };
  return (
    <details>
      <summary>{words.summary}</summary>
      <ol>
        <li>
          <a
            href="https://www.ois.dk"
            target="_blank"
            rel="noreferrer"
            onClick={() => {
              if (number !== null) void navigator.clipboard.writeText(String(number));
            }}
          >
            {number === null ? words.open : words.copyNumber(number)}
          </a>
        </li>
        <li>{number === null ? words.searchAddress : words.pasteNumber}</li>
        <li>{words.openAndCopy}</li>
        <li>{words.pasteHere}</li>
      </ol>
      <textarea
        aria-label={words.pageOfOis}
        rows={3}
        value={text}
        onChange={(event) => {
          setText(event.target.value);
          if (event.target.value.trim()) read(event.target.value);
          else reset();
        }}
      />
      {error && <p role="alert">{words.cannotRead(error.message)}</p>}
      {found?.length === 0 && <p>{words.foundNone}</p>}
      {found && found.length > 0 && (
        <>
          <p>{words.check}</p>
          <ul className="plans">
            {found.map(({ date, price, is_normal }) => (
              <li key={`${date} ${price}`}>{words.one(formatDate(date), kr(price), is_normal)}</li>
            ))}
          </ul>
          <div className="row">
            <button
              onClick={() => {
                onAdd(found);
                clear();
              }}
            >
              {found.length === 1 ? words.addOne : words.addMany(found.length)}
            </button>
            <button className="link" onClick={clear}>
              {words.doNotAdd}
            </button>
          </div>
        </>
      )}
    </details>
  );
}

function NewSale({ onAdd }: { onAdd: (sales: Sale[]) => void }) {
  const [date, setDate] = useState("");
  const [typed, setTyped] = useState("");
  const [note, setNote] = useState("");
  const words = texts().home.sales.newSale;
  const price = parseNumber(typed);
  const submit = (event: SubmitEvent) => {
    event.preventDefault();
    if (!date || !price) return;
    onAdd([{ date, price, is_normal: true, note: note.trim() }]);
    setDate("");
    setTyped("");
    setNote("");
  };
  return (
    <details>
      <summary>{words.summary}</summary>
      <form className="row" onSubmit={submit}>
        <input
          type="date"
          aria-label={words.date}
          required
          value={date}
          onChange={(event) => {
            setDate(event.target.value);
          }}
        />
        <input
          type="text"
          inputMode="numeric"
          aria-label={words.price}
          placeholder={words.pricePlaceholder}
          required
          value={typed}
          onChange={(event) => {
            setTyped(event.target.value);
          }}
        />
        <input
          type="text"
          aria-label={words.note}
          placeholder={words.notePlaceholder}
          value={note}
          onChange={(event) => {
            setNote(event.target.value);
          }}
        />
        <button disabled={!date || !price}>{words.add}</button>
      </form>
    </details>
  );
}

const kr = (amount: number) => `${formatNumber(Math.round(amount))} kr.`;
const percent = (share: number) => `${share > 0 ? "+" : ""}${formatNumber(Math.round(share * 1000) / 10)}`;
