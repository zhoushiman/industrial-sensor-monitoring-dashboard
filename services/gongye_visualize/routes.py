import operations


def refresh(cfg):
    for item in list:
        item.recv_topic = cfg.SUB_TOPIC + "/" + item.operation
        item.send_topic = cfg.PUB_TOPIC + "/" + item.operation


class Route(object):
    def __init__(self, desc, operation):
        self.desc = desc
        self.operation = operation
        self.func = getattr(operations, operation)


list = [
    Route(desc="""折线图""",
          operation="visualize_line_chart",
          ),
    Route(desc="""柱状图""",
          operation="visualize_bar_chart",
          ),
    Route(desc="""热力图""",
          operation="visualize_heatmap",
          )

]
