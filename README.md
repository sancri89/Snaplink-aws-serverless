# SnapLink – Serverless URL Shortener on AWS

SnapLink turns long URLs into short links and counts every click. It runs entirely on serverless AWS
services, so it costs almost nothing when idle and scales automatically with traffic.

**Business scenario:** a small agency with no IT team needs cheap, reliable short links for its
marketing campaigns, with no servers to patch or manage.

## Architecture

```
Browser ──► CloudFront ──► S3 (private bucket, static website)
   │
   └──► API Gateway (HTTP API)
            ├── POST /links   ──► Lambda (create) ──► DynamoDB: save short_code → long_url
            └── GET  /{code}  ──► Lambda (redirect) ──► DynamoDB: +1 click, read long_url ──► 302 redirect

CloudWatch: dashboard + error alarms ──► SNS ──► email
```

## AWS services used

| Service | Role |
| --- | --- |
| Amazon S3 | Stores the static front end in a **private** bucket |
| Amazon CloudFront | Serves the site over HTTPS; the only thing allowed to read the bucket (Origin Access Control) |
| Amazon API Gateway (HTTP API) | Public API: `POST /links` to create, `GET /{code}` to redirect |
| AWS Lambda (Python) | Creates short codes and handles redirects |
| Amazon DynamoDB | `snaplink-links` table, partition key `short_code`, on-demand capacity |
| AWS IAM | Least-privilege Lambda role: only `PutItem`, `GetItem`, `UpdateItem` on one table |
| Amazon CloudWatch + SNS | Dashboard, error alarms, and email alerts |

## Key design decisions

- **Safe, unique short codes.** Codes are 7 random characters from Python's `secrets` module
  (about 3.5 trillion combinations). A conditional write (`attribute_not_exists`) guarantees an
  existing link is never overwritten, with up to 5 retries on a collision.
- **URL validation.** Only `http`/`https` URLs with a real domain, up to 2,048 characters, are accepted;
  anything else gets a clear `400` error.
- **One database call per redirect.** The redirect function uses a single `UpdateItem` that both adds
  1 to the click counter and returns the original URL, which halves read/write cost.
- **No junk data.** A `ConditionExpression` (`attribute_exists(short_code)`) stops unknown codes from
  creating empty items; they get a clean 404 instead.
- **Accurate click counts.** Redirects return `302` with `Cache-Control: no-store`, so browsers don't
  cache the redirect and every click reaches the counter.
- **Redirect input validation.** Codes must be alphanumeric and at most 20 characters before touching the database.
- **Private bucket.** S3 blocks public access; a bucket policy allows reads only from this CloudFront
  distribution via the `AWS:SourceArn` condition.
- **Least privilege.** The Lambda role can touch only the `snaplink-links` table, with only the three
  actions it needs.

## Screenshots

**Live website (served through CloudFront)**
![SnapLink website](01-website.png)

**DynamoDB table with short links and click counts**
![DynamoDB items](02-dynamodb.png)

**API Gateway routes**
![API routes](04-api-routes.png)

**CloudFront distribution**
![CloudFront](05-cloudfront.png)

**CloudWatch dashboard**
![Dashboard](06-dashboard.png)

**Alarm email received after a controlled test failure**
![Alarm email](07-alarm-email.png)

## Repository contents

| File | Purpose |
| --- | --- |
| `index.html` | Front end (replace `YOUR-API-ID` with your API Gateway invoke URL) |
| `create_link.py` | Create function for `POST /links`: validates the URL, generates the short code, saves it to DynamoDB |
| `lambda_function.py` | Redirect function for `GET /{code}` |
| `lambda-dynamodb-policy.json` | Least-privilege IAM policy for the Lambda role |
| `s3-bucket-policy.json` | Bucket policy allowing only CloudFront (Origin Access Control) |

Account IDs, bucket names and distribution IDs are replaced with placeholders such as `<ACCOUNT_ID>`.

## What I learned

The purpose of this project was to practice the full job of a solutions architect: starting from a
client's business problem, choosing the right AWS services, and explaining why each choice fits.

The biggest lesson came from troubleshooting. My website returned an S3 "Access Denied" error, and I
had to go back step by step to find the cause. The bucket policy JSON had the wrong ARN: I had used the
bucket's ARN in the `AWS:SourceArn` condition instead of the CloudFront distribution's ARN, and some
values still had example names instead of my real resource names. I learned that the `Resource` line
says *what* can be accessed, while `AWS:SourceArn` says *who* is allowed, and both must match the real
resources.

I also learned how to serve a website securely through CloudFront with a private S3 bucket, how to
connect API Gateway to Lambda functions, and how to build a CloudWatch dashboard and alarms that email
me when errors happen. I tested the alarm by causing an error on purpose to prove it works.

## Next steps

- Rebuild the stack with Terraform so it can be deployed and deleted with one command
- Add user login with Amazon Cognito so each user can see their own links and click stats
