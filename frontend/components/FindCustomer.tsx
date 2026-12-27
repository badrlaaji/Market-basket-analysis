import Icon from "@/components/Icon";

/** A customer is on the phone: their number opens their card. A plain form, no JavaScript. */
export default function FindCustomer() {
  return (
    <form className="find" action="/win-back" role="search">
      <label className="visually-hidden" htmlFor="find-customer">
        Customer number
      </label>
      <input
        id="find-customer"
        type="search"
        name="customer"
        inputMode="numeric"
        pattern="[0-9]{1,9}"
        title="A customer number has digits only"
        placeholder="Customer no…"
        autoComplete="off"
        required
      />
      <button type="submit" aria-label="Find the customer">
        <Icon name="search" />
      </button>
    </form>
  );
}
