
const API_KEY = process.env.VAPI_PRIVATE_API_KEY;

async function listOutputs() {
  if (!API_KEY) {
    throw new Error("VAPI_PRIVATE_API_KEY is missing.");
  }

  const response = await fetch(
    "https://api.vapi.ai/structured-output",
    {
      method: "GET",
      headers: {
        Authorization: `Bearer ${API_KEY}`
      }
    }
  );

  const result = await response.json();

  if (!response.ok) {
    throw new Error(JSON.stringify(result, null, 2));
  }

  console.log("\nSTRUCTURED OUTPUTS IN VAPI");
  console.log("--------------------------------");

  console.log(JSON.stringify(result, null, 2));
}

listOutputs().catch(error => {
  console.error("FAILED:", error.message);
});
