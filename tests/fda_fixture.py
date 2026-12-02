"""Small HTML fixtures retaining the scope and layout of the published FDA pair."""

BASE_URL = "https://www.fda.gov/safety/recalls-market-withdrawals-safety-alerts/"
ORIGINAL = (
    "blueroot-health-issues-voluntary-allergy-alert-undeclared-egg-hazelnut-and-soy"
    "-vital-nutrients-aller"
)
REVISED = (
    "blueroot-health-expands-voluntary-allergy-alert-undeclared-egg-hazelnut-and-soy"
    "-vital-nutrients"
)
UPDATE_QUOTE = (
    "The initial recall, which included lots 25E04-A and 25E04-B, "
    "has been expanded to include all product made from lot 25E04."
)
EXPANSION = {"relation": "consolidated_expansion", "quote": UPDATE_QUOTE}
UNSUPPORTED = {"relation": "unsupported", "quote": ""}
UPC_100 = "693465000083"
UPC_200 = "693465000090"


def page(*, revised: bool) -> str:
    date = "2026-04-10" if revised else "2026-03-27"
    title = "Blueroot Health expands the Aller-C recall" if revised else "Blueroot Health recalls Aller-C"
    narrative = UPDATE_QUOTE if revised else "The company announces a recall of two Aller-C lots."
    lots = "25E04, 25E04-A,<br>25E04-B" if revised else "25E04-A, 25E04-B"
    return f"""
    <html><main>
    <h1>{title}</h1>
    <dl>
      <dt>Company Announcement Date:</dt><dd><time datetime="{date}T17:00:00Z"></time></dd>
      <dt>FDA Publish Date:</dt><dd><time datetime="{date}T04:00:00Z"></time></dd>
      <dt>Company Name:</dt><dd>Blueroot Health</dd>
    </dl>
    <h2 id="recall-announcement">Company Announcement</h2>
    <p>{narrative}</p>
    <table><thead><tr>
      <th>Product</th><th>Count</th><th>UPC</th><th>Lot Numbers</th><th>Expiration Date</th>
    </tr></thead><tbody>
      <tr><td>Vital Nutrients Aller-C</td><td>200</td>
        <td>693465524213,<br>{UPC_200}</td><td>25E04-B</td><td>05/27</td></tr>
      <tr><td>Vital Nutrients Aller-C</td><td>100</td>
        <td>693465524114,<br>{UPC_100}</td><td>{lots}</td><td>05/27</td></tr>
    </tbody></table>
    <h2>Company Contact Information</h2>
    </main></html>
    """
