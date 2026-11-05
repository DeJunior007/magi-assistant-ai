package br.com.dekasis.condessa.ui.gaveta

import java.time.OffsetDateTime

/** `ts` ISO 8601 da Ayanami (`…Z` ou `+00:00`) em ms; inválido → `null`. dono: A4.3. */
fun isoMs(ts: String?): Long? = ts?.let { runCatching { OffsetDateTime.parse(it).toInstant().toEpochMilli() }.getOrNull() }
