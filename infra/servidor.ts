import { fileURLToPath } from 'node:url';
import { App, CfnOutput, Duration, RemovalPolicy, Stack } from 'aws-cdk-lib';
import { AttributeType, BillingMode, Table } from 'aws-cdk-lib/aws-dynamodb';
import { Architecture, FunctionUrlAuthType, HttpMethod, InvokeMode, Runtime } from 'aws-cdk-lib/aws-lambda';
import { NodejsFunction } from 'aws-cdk-lib/aws-lambda-nodejs';
import { LogGroup, RetentionDays } from 'aws-cdk-lib/aws-logs';
import { StringParameter } from 'aws-cdk-lib/aws-ssm';

// El servidor de las conversaciones: una Lambda con dirección propia. Las claves ya están en SSM: son las de trainer.

const raiz = fileURLToPath(new URL('..', import.meta.url));
const ORIGEN = 'https://dgalreina.github.io';
const CLAVE_ANTHROPIC = '/trainer/anthropic-api-key';
const CLAVE_GOOGLE = '/trainer/google-tts-api-key';

const pila = new Stack(new App(), 'PrimaverasStack', {
  env: { account: process.env.CDK_DEFAULT_ACCOUNT, region: 'eu-west-1' },
});

/** La partida, para seguirla en otro aparato. Si se borra la pila, la tabla se queda: es lo hablado con todos. */
const partida = new Table(pila, 'Partida', {
  partitionKey: { name: 'cajon', type: AttributeType.STRING },
  billingMode: BillingMode.PAY_PER_REQUEST,
  pointInTimeRecoverySpecification: { pointInTimeRecoveryEnabled: true },
  removalPolicy: RemovalPolicy.RETAIN,
});

const charla = new NodejsFunction(pila, 'Charla', {
  entry: `${raiz}servidor/lambda.ts`,
  projectRoot: raiz,
  depsLockFilePath: `${raiz}package-lock.json`,
  runtime: Runtime.NODEJS_22_X,
  architecture: Architecture.ARM_64,
  memorySize: 512,
  timeout: Duration.seconds(45),
  environment: { ORIGEN, CLAVE_ANTHROPIC, CLAVE_GOOGLE, TABLA: partida.tableName },
  bundling: { minify: true, loader: { '.md': 'text' } },
  logGroup: new LogGroup(pila, 'Registro', { retention: RetentionDays.TWO_WEEKS, removalPolicy: RemovalPolicy.DESTROY }),
});
for (const [id, parameterName] of Object.entries({ ClaveAnthropic: CLAVE_ANTHROPIC, ClaveGoogle: CLAVE_GOOGLE })) {
  StringParameter.fromSecureStringParameterAttributes(pila, id, { parameterName }).grantRead(charla);
}

partida.grantReadWriteData(charla);

const direccion = charla.addFunctionUrl({
  authType: FunctionUrlAuthType.NONE,
  invokeMode: InvokeMode.RESPONSE_STREAM,
  cors: { allowedOrigins: [ORIGEN], allowedMethods: [HttpMethod.GET, HttpMethod.POST], allowedHeaders: ['content-type'], maxAge: Duration.hours(24) },
});
new CfnOutput(pila, 'Direccion', { value: direccion.url });
