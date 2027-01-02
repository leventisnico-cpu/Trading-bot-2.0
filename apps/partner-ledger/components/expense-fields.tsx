type Props = {
  people: { id: number; name: string }[];
  meId: number;
  currency: string;
  values: { description?: string; amount?: string; date: string; paidBy: number; sharedBy: number[] };
};

export function ExpenseFields({ people, meId, currency, values }: Props) {
  const label = (p: { id: number; name: string }) => (p.id === meId ? `${p.name} (you)` : p.name);
  return (
    <>
      <label>What was it for?<input name="description" maxLength={120} required defaultValue={values.description} placeholder="e.g. Office rent" /></label>
      <div className="pair">
        <label>Amount ({currency})<input name="amount" inputMode="decimal" required defaultValue={values.amount} placeholder="0.00" /></label>
        <label>Date<input name="date" type="date" required defaultValue={values.date} /></label>
      </div>
      <label>
        Who paid?
        <select name="paidBy" defaultValue={values.paidBy}>
          {people.map((p) => <option key={p.id} value={p.id}>{label(p)}</option>)}
        </select>
      </label>
      <fieldset>
        <legend>Split equally between</legend>
        {people.map((p) => (
          <label key={p.id} className="check">
            <input type="checkbox" name="sharedBy" value={p.id} defaultChecked={values.sharedBy.includes(p.id)} /> {label(p)}
          </label>
        ))}
      </fieldset>
    </>
  );
}
