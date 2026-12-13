# Vigila Backup

**Italiano** · [English](#english)

Vigila Backup legge le caselle email dove arrivano i report dei backup dei clienti e ti avvisa quando:

1. **il backup è fallito** (rosso);
2. **la mail del backup non è arrivata** entro l'orario previsto (rosso);
3. **il backup richiede attenzione**, cioè è finito con avvisi (giallo).

Quando il problema si risolve ti manda un messaggio di "risolto". Ha una dashboard web in italiano e inglese.

## Cosa sa fare

- **Più caselle**: legge da quante caselle IMAP vuoi (Gmail, Microsoft 365, Aruba, Register, server propri...). Ogni mail viene letta una sola volta e non viene mai cancellata né spostata. Se la stessa mail arriva in due caselle, viene contata una volta sola.
- **Più mittenti per job**: ogni job può accettare report da più indirizzi, anche con `*` (es. `*@cliente.it`), e si può limitare a una casella precisa.
- **Software riconosciuti**: Veeam (B&R, Agent, M365), Acronis, Synology (Hyper Backup, Active Backup), Proxmox (vzdump), Duplicati, Windows Server Backup. Per tutti gli altri (script robocopy/rsync/restic/borg, Time Machine, Cobian, Macrium...) c'è un riconoscimento a parole chiave in italiano e inglese, a cui puoi aggiungere parole tue per ogni job.
- **Mail mancanti**: per ogni job dici quando deve arrivare la mail (ogni giorno, dal lunedì al venerdì, giorni scelti, oppure "almeno ogni N ore").
- **Notifiche**: email (SMTP), Telegram, Microsoft Teams (webhook dei Workflow). Promemoria se il problema resta, riepilogo giornaliero dei warning, "preso in carico" e "silenzia 24 ore" dalla dashboard.
- **Mail non riconosciute**: le mail che non corrispondono a nessun job finiscono in una pagina dedicata; se sono di errore ti avvisa lo stesso.

## Installazione su Windows

1. Scarica `VigilaBackup-windows.zip` (dalla sezione Releases o dagli artifact della build) e scompattalo.
2. Apri PowerShell **come amministratore** nella cartella e lancia:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\install.ps1
   ```
3. Modifica `C:\ProgramData\Vigila Backup\config.yaml` (caselle, canali di notifica, clienti e job). Il file è leggibile solo da amministratori e SYSTEM.
4. Riavvia il servizio: `Stop-ScheduledTask 'Vigila Backup'; Start-ScheduledTask 'Vigila Backup'`.
5. Apri http://localhost:8420

Vigila Backup gira come attività pianificata all'avvio (account SYSTEM) e riparte da sola in caso di errore. Log in `C:\ProgramData\Vigila Backup\logs`.

Comandi utili (da `C:\Program Files\Vigila Backup`):

| Comando | A cosa serve |
|---|---|
| `vigila.exe test-mailbox` | prova l'accesso a tutte le caselle |
| `vigila.exe test-notify` | manda una notifica di prova su tutti i canali |
| `vigila.exe check` | legge le caselle una volta e stampa lo stato |
| `vigila.exe parse report.eml` | mostra cosa capisce Vigila Backup da una mail salvata |

Disinstallazione: `.\uninstall.ps1` (aggiungi `-RemoveData` per cancellare anche configurazione e storico).

### Note sulle caselle

- **Gmail / Google Workspace**: attiva IMAP e usa una *password per le app*.
- **Microsoft 365**: l'accesso IMAP con sola password è disattivato da Microsoft. Serve l'accesso OAuth2/Microsoft Graph, previsto nella prossima versione.

## Sviluppo

```bash
pip install -e ".[dev]"
pytest
vigila --config config.yaml run
```

La build per Windows (`windows/build.ps1`) gira in automatico su GitHub Actions a ogni push e allega lo zip a ogni tag `v*`.

---

## English

Vigila Backup reads the mailboxes where your customers' backup reports arrive and alerts you when a backup **failed**, when the **report mail did not arrive** in time, or when a backup **needs attention** (finished with warnings). It also tells you when things are back to normal. Web dashboard in Italian and English.

- **Multiple mailboxes** (any IMAP server); mail is only read, never deleted or moved; duplicates across mailboxes are counted once.
- **Multiple senders per job**, wildcards allowed, optionally restricted to one mailbox.
- **Built-in parsers**: Veeam, Acronis, Synology, Proxmox, Duplicati, Windows Server Backup, plus Italian/English keyword detection for anything else, with per-job custom words.
- **Missing-mail detection** with per-job schedules (daily, weekdays, chosen days, or "every N hours").
- **Alerts** via email, Telegram and Microsoft Teams, with reminders, a daily warning digest, acknowledge and 24-hour mute.

### Install on Windows

Unzip `VigilaBackup-windows.zip`, run `install.ps1` from an elevated PowerShell, edit `C:\ProgramData\Vigila Backup\config.yaml`, restart the `Vigila Backup` scheduled task and open http://localhost:8420. See the command table above (`test-mailbox`, `test-notify`, `check`, `parse`).

Microsoft 365 mailboxes need OAuth2 (planned); Gmail works with an app password.
