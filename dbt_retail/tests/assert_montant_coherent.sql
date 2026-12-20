-- Test singulier : montant = quantite x prix_unitaire (tolerance 1 centime). Retourne les lignes en erreur.
SELECT vente_id, quantite, prix_unitaire, montant
FROM {{ ref('gold_ventes') }}
WHERE ABS(montant - quantite * prix_unitaire) > 0.01
