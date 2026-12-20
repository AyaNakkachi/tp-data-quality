-- Test singulier : aucun montant, prix ou quantite <= 0
SELECT vente_id, quantite, prix_unitaire, montant
FROM {{ ref('gold_ventes') }}
WHERE montant <= 0 OR prix_unitaire <= 0 OR quantite <= 0
