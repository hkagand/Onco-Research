const compoundResponseStudies = {
  "jones-2005": {
    "name": "Jones ve ark. (2005)",
    "population": "Antrasiklin içeren tedavi sonrası ilerleyen ileri meme kanseri",
    "design": "Randomize faz 3 · 449 hasta · tek ajan kolları",
    "description": "Çalışmanın kendi yanıt ölçütleri kullanıldı. Objektif yanıt, tam ve kısmi yanıtların toplamıdır. Stabil hastalık, çalışmanın ayrı yanıt kategorisidir.",
    "comparison": "Objektif yanıt farkı için p = 0,10.",
    "url": "https://ascopubs.org/doi/pdfdirect/10.1200/JCO.2005.02.027?role=tab#page=5",
    "arms": {
      "paklitaksel": {
        "n": 224,
        "response": 56,
        "stable": 89,
        "response_ci": [
          19.3,
          30.7
        ],
        "severe_neutropenia": [
          121,
          222
        ]
      },
      "dosetaksel": {
        "n": 225,
        "response": 72,
        "stable": 86,
        "response_ci": [
          25.9,
          38.1
        ],
        "severe_neutropenia": [
          207,
          222
        ]
      }
    }
  }
};
