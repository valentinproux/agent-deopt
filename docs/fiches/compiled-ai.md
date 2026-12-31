# Compiled AI (arXiv 2604.05150)

Trooskens et al. (XY.AI Labs et universités). [Article](https://arxiv.org/abs/2604.05150). Lecture : corps complet,
outillée.

**Question.** Peut-on n'utiliser un LLM qu'une fois, pour écrire le code d'un processus, puis s'en passer ?

**Méthode.** À partir d'une description YAML, un modèle remplit des fonctions courtes dans des gabarits. Le code passe
quatre contrôles (sécurité, syntaxe, exécution, exactitude) avec régénération en cas d'échec. Des appels bornés au modèle
restent permis pour les étapes sémantiques.

**Chiffres clés**
- Appels de fonctions, 400 cas : 96 % de réussite, coût amorti vers 17 transactions.
- 5 680 factures DocILE, champs principaux : 80,0 % avec appels bornés, autant qu'un LLM direct ; 20,3 % avec des
  expressions régulières seules.
- Latence sur factures : médiane 2,7 s, moyenne 10,3 s à cause des reprises.

**Limites.** Deux types de tâches. La dérive longue n'est pas caractérisée. Les chiffres de sécurité diffèrent entre le
résumé et le corps du texte.

**Ce que nous en tirons**
- Même terrain que notre démo : lire une facture réelle demande une étape sémantique. Le tout-code vaut pour la décision,
  pas pour l'extraction.
- DocILE est un jeu à examiner pour sortir du synthétique, licence à vérifier.
- Le besoin de surveiller la dérive est posé sans être traité.
