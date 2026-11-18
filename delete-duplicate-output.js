
const API_KEY = process.env.VAPI_PRIVATE_API_KEY;

const DUPLICATE_ID =
  "421911e6-c36a-401e-b800-ea183de997ba";

const KEEP_ID =
  "c0273a68-cc9a-4a26-8c2e-05957923b236";

async function deleteDuplicate() {
  if (!API_KEY) {
    throw new Error("VAPI_PRIVATE_API_KEY is missing.");
  }

  if (DUPLICATE_ID === KEEP_ID) {
    throw new Error("Safety check failed: IDs match.");
  }

  console.log("Deleting duplicate Structured Output...");

  const response = await fetch(
    `https://api.vapi.ai/structured-output/${DUPLICATE_ID}`,
    {
      method: "DELETE",
      headers: {
        Authorization: `Bearer ${API_KEY}`
      }
    }
  );

  const result = await response.json();

  if (!response.ok) {
    throw new Error(
      `Vapi API Error (${response.status}): ${
        JSON.stringify(result, null, 2)
      }`
    );
  }

  console.log("\nSUCCESS: Duplicate deleted!");
  console.log("Deleted ID:", result.id);
  console.log("Preserved ID:", KEEP_ID);
}

deleteDuplicate().catch(error => {
  console.error("\nFAILED:", error.message);
  process.exitCode = 1;
});
