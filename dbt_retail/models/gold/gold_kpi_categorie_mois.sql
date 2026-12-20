-- Gold : KPI agreges par categorie et par mois (ventes payees uniquement)
SELECT
    categorie,
    mois,
    COUNT(*)::integer                         AS nb_ventes,
    SUM(quantite)::integer                    AS quantite_totale,
    ROUND(SUM(montant), 2)::numeric(14,2)     AS ca_total,
    ROUND(AVG(montant), 2)::numeric(12,2)     AS panier_moyen
FROM {{ ref('gold_ventes') }}
WHERE est_paye
GROUP BY categorie, mois
ORDER BY categorie, mois
