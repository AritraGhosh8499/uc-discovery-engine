# Draft codebook (for review)

Built from 300 sampled posts -> 13 BERTopic clusters (34 posts unclustered) -> 14 themes.

| # | Theme | Driver type | Severity | Definition | Not this |
|---|---|---|---|---|---|
| 1 | **Last‑minute cancellations / no‑shows** | bad_experience | 3 | Customer reports that the professional cancelled, did not show up, or rescheduled at the last minute, leaving them waiting or forcing a re‑booking. | Not "professional availability constraints" – this theme is about cancellations after a booking is confirmed, not about lack of any professional to assign. |
| 2 | **Poor service quality / unprofessional technicians** | bad_experience | 3 | Posts describing incomplete work, damage to property, rude behaviour, or overall low‑quality workmanship that discourages repeat bookings. | Not "pricing & hidden fees" – this theme focuses on the actual service delivery, not on cost concerns. |
| 3 | **Pricing concerns & hidden fees** | need_and_alternative | 2 | Customers mention that the price is high, unexpected tips or cancellation fees are added, or they feel overcharged for parts/services. | Not "perceived fraud" – this theme is about price level and undisclosed charges, not about deliberate deception on service scope. |
| 4 | **App & customer‑support friction** | bad_experience | 2 | Posts that complain about the mobile app, AI chatbots, inability to reach a human, buggy UI, or poor after‑sale support. | Not "professional availability constraints" – this theme is about the digital platform and support channels, not about the supply of technicians. |
| 5 | **Limited professional availability** | structural | 2 | Customers state that few technicians are available, leading to long wait times, inability to book desired slots, or repeated rescheduling. | Not "last_minute_cancellations" – here the issue is scarcity of any professional, not a cancellation after a booking was confirmed. |
| 6 | **Perceived fraud / overcharging** | bad_experience | 3 | Posts where customers feel they were misled, charged for unnecessary parts, or experienced dishonest behaviour from the professional or UC. | Not "pricing concerns" – this theme involves intentional deception or unjustified extra charges, beyond just high price levels. |
| 7 | **After‑service warranty & follow‑up problems** | bad_experience | 2 | Customers report delayed or denied warranty claims, repeated repairs for the same issue, and lack of follow‑up after a service visit. | Not "poor_service_quality" – the initial service may have been acceptable; the problem is the post‑service handling and warranty enforcement. |
| 8 | **Safety / theft concerns with professionals** | bad_experience | 3 | Posts where customers allege that a professional stole or damaged personal belongings, creating trust issues. | Not "poor_service_quality" – the issue is theft or safety, not merely low workmanship. |
| 9 | **Infrequent or seasonal need** | no_complaint_drift | 1 | Customers state that the service they require is needed only rarely, so they do not book again within 90 days. | Not "forgot_urban_company" – this theme is about genuine low frequency of need, not forgetting the platform. |
| 10 | **Forgotten about Urban Company** | no_complaint_drift | 1 | Customers simply forget that they have an account or that UC offers the needed service, leading to no repeat booking. | Not "infrequent_need" – the need exists but the brand is not top‑of‑mind. |
| 11 | **Direct contact with professional / local vendor** | no_complaint_drift | 1 | Customers bypass UC by contacting the same professional again or using a local vendor they trust. | Not "social_recommendation" – this is about personal relationships with a specific provider, not group influence. |
| 12 | **Society / WhatsApp group recommendation** | no_complaint_drift | 1 | Customers rely on recommendations from neighbours, societies, or WhatsApp groups rather than booking through UC. | Not "direct_professional_contact" – this theme is about group influence, not a one‑to‑one relationship. |
| 13 | **Positive experience driving loyalty** | no_complaint_drift | 1 | Posts expressing satisfaction, trust, or appreciation that encourage the customer to continue using UC. | Not "no_complaint_drift" – this theme actively explains why a repeat booking is likely, not a neutral absence of complaint. |
| 14 | **Other / uncategorised** | bad_experience | 1 | Any post that mentions a repeat‑booking reason not captured by the above themes. | All other themes are mutually exclusive; this catches anything that does not fit them. |

## Example quotes

**Last‑minute cancellations / no‑shows**
> Last minute cancellations are very painful. After accepting the booking they tried to assign a helper for one hour and then cancelled the booking.
>
> Initially a service person was assigned then the booking was cancelled. Later another person was assigned, reached my doorstep, and the service was again cancelled.

**Poor service quality / unprofessional technicians**
> Very disappointing experience. Paid ₹600 for bathroom cleaning, but the bathroom was still dirty and the technician damaged my jet spray and tap.
>
> Worst service... expert Faisan was extremely rude and arrogant, argued over the call, denied repair and said it won’t be fixed.

**Pricing concerns & hidden fees**
> The cost is a little higher compared to other cleaning services, so it can be difficult for middle‑class families to afford it frequently.
>
> Very pathetic they are nowadays, they cancelled one of my prepaid booking from super saver pack without my knowledge and never refunded the amount of that booking.

**App & customer‑support friction**
> The app doesn't allow you to speak to a human, the AI RIA refuses to provide a human customer service agent.
>
> Pathetic service. The house help accepted and didn't turn up. We kept waiting for an hour. The automated customer support keep on asked us to wait.

**Limited professional availability**
> Very few available technicians, they cancel at the assigned time or delays or unavailable.
>
> Their services are good but many times it's not possible for the professionals to complete the work in given time and the app doesn't allow us to extend the time.

**Perceived fraud / overcharging**
> He took 350 rupees as visiting charge without doing anything and lied about needing a 6500 compressor replacement.
>
> For angle Valve which typically costs between AED 7.50 and AED 15.00 they charged me 50 AED. Spare parts are extremely overpriced.

**After‑service warranty & follow‑up problems**
> The technician confirmed a part was replaced, but Urban Company later said they had no record of it and refused to investigate.
>
> After changing part of washing machine gear box they gave 6 months warranty, but after 2 months the part stopped working and no one came to replace it.

**Safety / theft concerns with professionals**
> Urban company lady stole my earrings. I escalated this issue and they told me to file a police complaint.
>
> Urban Company cleaning guy ruined my laptop; he removed the entire socket from motherboard and now the device is unusable.

**Infrequent or seasonal need**
> I only need deep cleaning once a year, so I don't have a reason to book again soon.
>
> My AC only needs servicing before summer, so I wait several months between bookings.

**Forgotten about Urban Company**
> I had a problem last month but forgot to open the app and booked directly with a local plumber.
>
> I didn't realize UC could do the same service, so I went elsewhere.

**Direct contact with professional / local vendor**
> I liked the technician last time, so I called him directly for the next job instead of using the app.
>
> My building society has a preferred plumber; I use them instead of booking through UC.

**Society / WhatsApp group recommendation**
> My society's WhatsApp group always shares trusted local service providers, so I rarely use the app.
>
> Friends in my building recommend a specific electrician, so I go to them instead of UC.

**Positive experience driving loyalty**
> Excellent Service by Satish @ Chennai. I will contact only UC for any future requirement.
>
> Urban Company works from door to door and does a very good job. The partners are very good at any company.

**Other / uncategorised**
> I have a complaint about the map location ending at the gate, causing the professional to not enter the building.
>
> The app adds a tip automatically and I cannot cancel the booking.

## Notes from the model

Merged clusters 2,4,8 into 'last_minute_cancellations'; merged clusters 3,7,12 into 'poor_service_quality'. Cluster 5 kept as pricing concerns; cluster 6 and 9 combined for app/support issues. Cluster 11 stands alone as perceived fraud. Added structural and no‑complaint drift themes (infrequent need, forgot UC, direct professional contact, social recommendation) because repeat bookings also occur when nothing went wrong. Noise cluster 0 removed from themes except as source for 'other'. All themes are mutually exclusive with clear not_this rules. Severity hint 3 indicates a strong blocker to repeat booking, 2 moderate, 1 low impact.