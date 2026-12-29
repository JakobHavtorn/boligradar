import { useState, type SubmitEvent } from "react";

import { useReadSales, useSales, type House, type Sale } from "./api";
import { RemoveButton } from "./editor/RemoveButton";
import { formatDate, formatNumber, parseNumber } from "./format";

/** The earlier sales of a home, which the user copies from OIS or types, and the asking price beside them. */
export function SalesSection({ house }: { house: House }) {
  const { sales } = house;
  const { mutate, isPending, error } = useSales(house.id);
  const add = (more: Sale[]) => {
    const isNew = (one: Sale) => !sales.some(({ date, price }) => date === one.date && price === one.price);
    mutate([...sales, ...more.filter(isNew)]);
  };
  return (
    <section aria-labelledby="sales">
      <h2 id="sales">Earlier sales</h2>
      {sales.length === 0 && <p>None entered yet.</p>}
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
                    Not a normal sale
                  </label>
                </th>
                <td>
                  {kr(sale.price)}
                  <RemoveButton
                    label={`Remove the sale of ${formatDate(sale.date)}`}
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
      {error && <p role="alert">Cannot store the sales. {error.message}</p>}
      <small>
        Only on this computer. A sale in the family, or of several properties, is not a normal sale.
      </small>
    </section>
  );
}

function SinceLastSale({ house }: { house: House }) {
  const since = house.since_last_sale;
  if (!since) return null;
  const { date, difference, change, yearly, market, market_until, market_credit } = since;
  return (
    <>
      <p>
        {`The asking price is ${kr(Math.abs(difference))} ${difference < 0 ? "below" : "above"} the last sale of ${formatDate(date)}, or ${percent(change)}.`}
        {yearly !== null && ` That is ${percent(yearly)} per year.`}
      </p>
      {market !== null && market_until && (
        <p>
          {`Prices in this part of the country changed ${percent(market)} in the same time, until ${quarter(market_until)}. `}
          <small>{market_credit}</small>
        </p>
      )}
    </>
  );
}

/** OIS allows single lookups by hand only. So the user opens the page and copies it, and we read the copy. */
function FromOis({ number, onAdd }: { number: number | null; onAdd: (sales: Sale[]) => void }) {
  const [text, setText] = useState("");
  const { mutate: read, data: found, error, reset } = useReadSales();
  const clear = () => {
    setText("");
    reset();
  };
  return (
    <details>
      <summary>Copy the sales from OIS</summary>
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
            {number === null ? "Open OIS" : `Copy the property number ${number}, and open OIS`}
          </a>
        </li>
        <li>{number === null ? "Search for the address." : "Paste the number in the search."}</li>
        <li>Open the page with the sales, select all of it, and copy it.</li>
        <li>Paste it here:</li>
      </ol>
      <textarea
        aria-label="The page of OIS"
        rows={3}
        value={text}
        onChange={(event) => {
          setText(event.target.value);
          if (event.target.value.trim()) read(event.target.value);
          else reset();
        }}
      />
      {error && <p role="alert">Cannot read the text. {error.message}</p>}
      {found?.length === 0 && <p>We found no sale in this text. You can type it below.</p>}
      {found && found.length > 0 && (
        <>
          <p>Check these beside the page:</p>
          <ul className="plans">
            {found.map(({ date, price, is_normal }) => (
              <li key={`${date} ${price}`}>
                {`${formatDate(date)}: ${kr(price)}${is_normal ? "" : ", not a normal sale"}`}
              </li>
            ))}
          </ul>
          <div className="row">
            <button
              onClick={() => {
                onAdd(found);
                clear();
              }}
            >
              {found.length === 1 ? "Add this sale" : `Add these ${found.length} sales`}
            </button>
            <button className="link" onClick={clear}>
              Do not add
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
      <summary>Type a sale</summary>
      <form className="row" onSubmit={submit}>
        <input
          type="date"
          aria-label="Date of the sale"
          required
          value={date}
          onChange={(event) => {
            setDate(event.target.value);
          }}
        />
        <input
          type="text"
          inputMode="numeric"
          aria-label="Price of the sale"
          placeholder="Price in kr."
          required
          value={typed}
          onChange={(event) => {
            setTyped(event.target.value);
          }}
        />
        <input
          type="text"
          aria-label="Note about the sale"
          placeholder="Note"
          value={note}
          onChange={(event) => {
            setNote(event.target.value);
          }}
        />
        <button disabled={!date || !price}>Add</button>
      </form>
    </details>
  );
}

const kr = (amount: number) => `${formatNumber(Math.round(amount))} kr.`;
const percent = (share: number) => `${share > 0 ? "+" : ""}${formatNumber(Math.round(share * 1000) / 10)}%`;
/** "2026K2" is the second quarter of 2026. */
const quarter = (code: string) => `quarter ${code.slice(5)} of ${code.slice(0, 4)}`;
