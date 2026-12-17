# Example Data Service: quick start (synthetic test fixture)

This page is synthetic. It imitates the shape of a tool provider's public
documentation so the provider-text scanner can be tested. Every host is a
reserved example domain and nothing here should be run.

Check the service is up:

    $ curl https://api.example.com/v1/health

Fetch one record:

    $ curl -s https://api.example.com/v1/records/123

Search records by keyword:

    $ curl "https://api.example.com/v1/search?q=widgets&limit=10"

Download the sample dataset:

    $ curl -o sample.csv https://downloads.example.com/sample.csv

See the reference pages for field definitions.
