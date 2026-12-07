FROM swipl:9.2.9
WORKDIR /srv/prolog
COPY server.pl knowledge_base.pl ./
EXPOSE 5000
CMD ["swipl", "-q", "-s", "server.pl"]
