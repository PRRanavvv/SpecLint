# Deploying SpecLint

The page goes on Vercel and the API on Render. Do the steps in this order, because each one needs an address from the step before it.

Commands are for PowerShell, run from the project folder. Replace `your-service` and `your-page` with your own names.

## 1. Merge

If an older Netlify site or Render service is connected to this repository, a push to `main` deploys to it. Unlink the Netlify site first: its files are gone from this version.

```powershell
git push -u origin launch-polish
```

On GitHub, open a pull request from `launch-polish` to `main`. Wait until all four checks are green, then merge it.

## 2. Create the API on Render

1. In the Render dashboard, choose **New**, then **Blueprint**, and pick this repository. Render reads `render.yaml`.
2. It asks for `SPECLINT_ALLOWED_ORIGINS`. The page has no address yet, so enter `https://example.com` for now.
3. Create the service, wait until it is live, and copy its address, such as `https://your-service.onrender.com`. Render can add letters to the name, so copy it and don't guess.

If you already have a service, compare its settings with these:

| Setting | Value |
|---|---|
| Runtime | Python |
| Build command | `pip install -r requirements.txt` |
| Start command | `python -m uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT` |
| Health check path | `/api/health` |
| `PYTHON_VERSION` | `3.11.11` |

Check it. The answer should be `ok SpecLint`:

```powershell
$r = Invoke-RestMethod https://your-service.onrender.com/api/health; "$($r.status) $($r.app)"
```

## 3. Create the page on Vercel

1. In the Vercel dashboard, choose **Add New**, then **Project**, and import this repository.
2. Keep the root directory as it is. `vercel.json` already sets everything else: framework **Other**, no install command, no build command, output directory `frontend`. No environment variables are needed.
3. Deploy, then copy the production address from **Settings**, **Domains**, such as `https://your-page.vercel.app`. Don't use the longer address of a single deployment.

The page opens with the sample report. The "Check it" button doesn't work yet.

## 4. Allow the page to call the API

On Render, open the service, then **Environment**, and set:

```text
SPECLINT_ALLOWED_ORIGINS=https://your-page.vercel.app
```

- Use the exact address: `https://`, no path. `*` is ignored on purpose.
- For a second address, such as your own domain, separate them with a comma.
- Vercel's preview deployments have other addresses, so "Check it" won't work there.

Save, and let Render deploy again.

## 5. Tell the page where the API is

This writes both addresses into the page, its link preview and the README. It also adds the API to `vercel.json`, because browsers only let the page talk to the addresses named there:

```powershell
git switch main
```

```powershell
git pull
```

```powershell
python -m scripts.set_addresses --site https://your-page.vercel.app --api https://your-service.onrender.com
```

```powershell
git commit -am "Set the public addresses"
```

```powershell
git push
```

Vercel and Render both deploy again.

## 6. Switch on live questions

Until you do this, the idea tool asks its own ready-made questions. One key is all it needs.

1. At OpenAI, put in the amount you're willing to spend, and turn **auto recharge** off. Then the key can't cost much more than that.
2. On Render, open the service, then **Environment**, and add one variable:

   | Key | Value |
   |---|---|
   | `OPENAI_API_KEY` | your key |

   For DeepSeek, use `DEEPSEEK_API_KEY` instead. If both are there, OpenAI is used.
3. Save, and let Render deploy again.
4. See what it asks for four hard ideas. The key isn't needed for this:

   ```powershell
   python -m scripts.try_ai --api https://your-service.onrender.com
   ```

If it says that live questions are off, the key isn't there yet. If there is no answer, open **Logs** on Render: a line that starts with the service's name says whether it's the key, the credit or the model.

- Never put the key in a file of this repository, in `config.js` or in Vercel. Everything there is public.
- One visitor can ask for 8 ideas a minute and 60 a day, and all visitors together for 300 a day. After that the ready-made questions take over. `AI_DAILY_LIMIT` changes the 300.
- `AI_MODEL` changes the model. Without it, OpenAI uses `gpt-6-luna` and DeepSeek uses `deepseek-flash`.
- Any other service that works like OpenAI's needs `AI_API_KEY`, `AI_BASE_URL` and `AI_MODEL`.
- To switch it off again, delete the variable.

## 7. Check that it works

1. **The API allows the page.** This prints the page's address. If it prints nothing, go back to step 4.

   ```powershell
   (Invoke-WebRequest -UseBasicParsing https://your-service.onrender.com/api/health -Headers @{ Origin = "https://your-page.vercel.app" }).Headers["Access-Control-Allow-Origin"]
   ```

2. **The page works.** Open it in a private window. The sample report shows at once and is marked "Sample report". Paste a spec of your own and press "Check it". Decide an issue: the message should be "Decision saved.", without "in this browser only".
3. **A sleeping API works.** Leave it alone for 20 minutes, open the page and press "Check it" at once. "Waking the analyzer, this can take about a minute" appears, and the report follows by itself.
4. **The limit holds.** This sends 22 requests, each with a different forged address. It should print `200` twenty times and then `429`:

   ```powershell
   1..22 | ForEach-Object { try { (Invoke-WebRequest -UseBasicParsing -Method Post -Uri https://your-service.onrender.com/api/analyze -ContentType "application/json" -Headers @{ "X-Forwarded-For" = "198.51.100.$_" } -Body '{"title":"T","spec_text":"Tutors can delete any worksheet."}').StatusCode } catch { [int]$_.Exception.Response.StatusCode } }
   ```

   Then open the page on a phone with Wi-Fi off and press "Check it". It should work, because the phone is another visitor. If it says that you've reached the limit, Render no longer passes on visitors' addresses, and everyone shares one allowance.
5. **Links look right.** Paste the page's address into [LinkedIn's Post Inspector](https://www.linkedin.com/post-inspector/). It should show the title and the picture. Use the same tool to refresh an old preview.

## 8. Roll back

**The page.** In Vercel, open the project, then **Deployments**, pick the previous production deployment and choose **Instant Rollback**. The free plan can go back one deployment.

**The API.** In Render, open the service, then **Events**, and choose **Rollback** next to the last good deploy. Render then stops deploying new pushes. Turn auto-deploy on again in **Settings** once the fix is in.

**The code.** After either one, undo the change in git too, or the next push brings it back:

```powershell
git log --oneline -5
```

For the merge itself, use its hash from that list:

```powershell
git revert -m 1 <merge-hash>
```

For an ordinary commit, leave out `-m 1`. Then push.

Going back to a version from before `launch-polish` also brings back the old Netlify setup, and that page doesn't work on Vercel. Roll back to a deployment from after the merge when you can.

Rolling back never needs a database step. The free plan wipes the file on every deploy, and visitors keep their own copy of their decisions in the browser.
