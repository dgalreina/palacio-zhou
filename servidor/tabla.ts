import { ConditionalCheckFailedException, DynamoDBClient, PutItemCommand, ScanCommand, TransactionCanceledException, TransactWriteItemsCommand } from '@aws-sdk/client-dynamodb';
import type { Almacen, Cajones } from './partida.ts';

// La partida en DynamoDB: un cajón en cada fila, y otra que dice qué aparato la tiene.

const SESION = 'sesion';

export function enTabla(TableName: string): Almacen {
  const db = new DynamoDBClient();
  const fila = (cajon: string, valor: string) => ({ cajon: { S: cajon }, valor: { S: valor }, cuando: { S: new Date().toISOString() } });
  return {
    async leer() {
      const cajones: Cajones = {};
      let sesion: string | undefined;
      let ExclusiveStartKey;
      do {
        const { Items = [], LastEvaluatedKey }: { Items?: Record<string, { S?: string }>[]; LastEvaluatedKey?: Record<string, never> } = (await db.send(new ScanCommand({ TableName, ConsistentRead: true, ExclusiveStartKey }))) as never;
        for (const { cajon, valor } of Items) {
          if (cajon?.S === SESION) sesion = valor?.S;
          else if (cajon?.S && valor?.S !== undefined) cajones[cajon.S] = valor.S;
        }
        ExclusiveStartKey = LastEvaluatedKey;
      } while (ExclusiveStartKey);
      return { sesion, cajones };
    },
    async tomar(sesion, si) {
      try {
        await db.send(
          new PutItemCommand({
            TableName,
            Item: fila(SESION, sesion),
            ...(si !== undefined && { ConditionExpression: 'attribute_not_exists(cajon) OR valor = :si', ExpressionAttributeValues: { ':si': { S: si } } }),
          }),
        );
        return true;
      } catch (error) {
        if (error instanceof ConditionalCheckFailedException) return false;
        throw error;
      }
    },
    async guardar(sesion, cajones) {
      try {
        await db.send(
          new TransactWriteItemsCommand({
            TransactItems: [
              { ConditionCheck: { TableName, Key: { cajon: { S: SESION } }, ConditionExpression: 'valor = :s', ExpressionAttributeValues: { ':s': { S: sesion } } } },
              ...Object.entries(cajones).map(([cajon, valor]) => ({ Put: { TableName, Item: fila(cajon, valor) } })),
            ],
          }),
        );
        return true;
      } catch (error) {
        // Se cancela también si dos envíos se cruzan: eso no es que la tenga otro.
        if (error instanceof TransactionCanceledException && error.CancellationReasons?.[0]?.Code === 'ConditionalCheckFailed') return false;
        throw error;
      }
    },
  };
}
