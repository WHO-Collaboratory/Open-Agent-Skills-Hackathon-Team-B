## highlights

- **Transmission is rising in complete periods.** Confirmed cases reported in {{period}} were {{C2}}, {{C2.trend}} on the previous period ({{C2.previous}}); validated alerts, the timeliest signal, were {{V4.trend}}.
- **Every ward is affected; Lifelo and Mita health zones carry the most cases.** Confirmed cases are recorded in {{C7}} of {{C7.denominator}} wards; Dabel has the most confirmed cases ({{ward:Dabel.confirmed}}, {{ward:Dabel.rate_per_100k}} per 100,000).
- **Young children and school-age children have the highest rates.** The rate is {{age:0-4.rate_per_100k}} per 100,000 in the 0-4 group and {{age:5-14.rate_per_100k}} per 100,000 in the 5-14 group, against {{age:15-64.rate_per_100k}} in the 15-64 group.
- **Hospital beds may be close to full.** An estimated {{S8}} patients are in hospital against {{S9.denominator}} outbreak beds ({{S9}}); the referral hospital may be over capacity ({{hospital:Referral hospital.use_pct}}). These are line-list estimates, not bed returns.
- **Vaccination continues at a flat, supply-limited rate.** {{X1}} doses have been given, about {{X2d}} a day, a crude coverage of {{X3}}.
- **The most recent counts are incomplete and do not show a fall.** Onset-date counts are incomplete for the last {{param:provisional_onset_days}} days and {{C3}} suspected cases are still awaiting a test.

## time.shows

{{C2}} confirmed cases were reported in {{period}}, {{C2.trend}} on {{previous_period}} ({{C2.previous}}). Validated alerts were {{V4}} in the period, {{V4.trend}} on the previous period. Test positivity was {{V7p}} in the period against {{V7}} cumulatively. Confirmed cases by onset date rose in every complete week of the week-by-week table. {{meta:confirmed_without_onset_date}} confirmed cases have no onset date and do not appear on the onset curve.

## time.means

Judged from complete periods only, transmission is still rising. The descriptive doubling time of confirmed cases was {{C9.days}} over the last complete two weeks; this is not a reproduction number. The low bars at the right of the onset and reporting curves are reports and test results still to come; they will rise and must not be read as a decline. Rising test positivity suggests a growing share of alerts are true cases, which is consistent with increasing transmission rather than only more testing.

## place.shows

Confirmed cases are recorded in {{C7}} of {{C7.denominator}} wards. Lifelo health zone has the highest rate ({{zone:Lifelo.rate_per_100k}} per 100,000), followed by Mita ({{zone:Mita.rate_per_100k}} per 100,000); Ostan has the lowest ({{zone:Ostan.rate_per_100k}} per 100,000). Dabel, where the earliest case was reported, has the most confirmed cases ({{ward:Dabel.confirmed}}) and a high rate ({{ward:Dabel.rate_per_100k}} per 100,000). Feka has the highest rate ({{ward:Feka.rate_per_100k}} per 100,000), but its population is very small ({{ward:Feka.population}}), so its rate moves a long way on a few cases; Nosmi and Renlo are also small wards with high rates.

## place.means

Low rates in some wards may partly reflect weaker detection: {{V5}} wards investigated under {{param:investigation_target_pct}} of alerts, including Ostsa, Mimo and Velbelfe. Ostan health zone combines the lowest rate with an investigation rate of {{zone:Ostan.investigation_rate_pct}}. The data cannot say where people were infected, so ward rates describe where cases live, not where transmission happens.

## person.shows

Rates are highest in the 0-4 group ({{age:0-4.rate_per_100k}} per 100,000) and the 5-14 group ({{age:5-14.rate_per_100k}} per 100,000), and lower in the 15-64 group ({{age:15-64.rate_per_100k}}) and the 65+ group ({{age:65+.rate_per_100k}}). The median age of confirmed cases is {{P3}} years (interquartile range {{P3.q1}} to {{P3.q3}}). {{sex:Female.confirmed}} confirmed cases are female and {{sex:Male.confirmed}} male. Age is missing for {{age:Unknown.confirmed}} confirmed cases and sex for {{sex:Unknown.confirmed}}.

## person.means

The concentration in children suggests that schools, childcare and households with children may be important settings, and that young children and older adults, who are admitted most often ({{age:0-4.admitted_pct}} and {{age:65+.admitted_pct}} of confirmed cases), may need priority for protection. The data cannot show where infections took place, and differences in testing by age cannot be ruled out.

## severity.shows

{{S1}} deaths are recorded among confirmed and suspected cases, {{S2}} of them in the period ({{S2.trend}} on {{S2.previous}}). Hospital admissions total {{S3}}, with {{S4}} in the period ({{S4.trend}} on {{S4.previous}}). Fatality is {{S6}} among all confirmed cases and {{S7}} among confirmed cases with a known outcome; neither is reliable alone, because many recent cases have no outcome yet (which lowers the first) and deaths are recorded sooner than recoveries for some cases (which can raise the second). An estimated {{S8}} patients are in hospital against {{S9.denominator}} outbreak beds ({{S9}}), estimated from the line list, not from bed returns.

## severity.means

Deaths lag behind cases, so deaths will keep rising for some weeks even if transmission slows. Bed pressure appears greatest at the referral hospital ({{hospital:Referral hospital.use_pct}} estimated use). The occupancy estimate counts every record with a hospital and no outcome, so it needs confirming against daily bed returns before any decision on surge capacity.

## surveillance.shows

{{V2}} of alerts were investigated and {{V3}} of investigated alerts were validated. {{V5}} of {{V5.denominator}} wards investigated under {{param:investigation_target_pct}} of alerts: {{V5.wards}}. The median time from onset to reporting was {{V9.days}} (interquartile range {{V9.q1}} to {{V9.q3}}) and from reporting to test {{V10.days}}. {{C3}} suspected cases are awaiting a test.

## surveillance.means

Testing appears to keep pace with reporting, with most records tested within about a day of being reported. Cases are most likely to be missed in the wards investigating fewer alerts. The suspected cases awaiting a test are recent reports, not a backlog, and will add to the confirmed count.

## vaccination.shows

{{X1}} vaccine doses have been given since vaccination began, {{X2}} in the period ({{X2.trend}} on the previous period), about {{X2d}} a day. Crude coverage is {{X3}}, assuming one dose per person and the whole population eligible. Ward coverage ranges from {{X4.lowest.value}} in {{X4.lowest.ward}} to {{X4.highest.value}} in {{X4.highest.ward}}.

## vaccination.means

At the current rate it would take about {{X6.days}} to cover the whole population, which is illustrative and assumes supply does not change. {{X5.wards}} combines a high rate with low coverage. This report does not assess whether the vaccine is reducing transmission or severity.

## contacts.shows

{{T1}} contacts have been listed, {{T2}} per confirmed case. {{T3}} are under active follow-up, {{T4}} were lost to follow-up and {{T5}} became cases.

## contacts.means

With fewer than one contact listed per confirmed case, contact listing does not appear to keep up with case numbers. In the survey of contacts, {{K1}} had antibodies and {{K2}} of those were never notified as cases, which suggests many infections are not detected; this applies to contacts of cases only and is not a city-wide figure.

## outlook

No model estimates were supplied to this report, so it gives no reproduction number, projection or vaccine effect. From descriptive data alone, case counts, validated alerts, admissions and deaths all rose in the latest complete period, and the separate modelling annex should be read for projections.

## actions

- **Hospital capacity:** Consider confirming bed use against daily bed returns, starting with the referral hospital, and preparing surge beds.
- **Detection:** Consider reinforcing alert investigation in the {{V5}} wards under the investigation threshold.
- **Vaccination:** Review the allocation of the limited daily doses towards high-rate, low-coverage wards such as {{X5.wards}} and towards groups admitted most often.
- **Contact tracing:** Consider additional tracing staff, given {{T2}} contacts listed per confirmed case and {{T4}} lost to follow-up.
- **Testing:** Confirm that the {{C3}} suspected cases awaiting a test are tested promptly.
